// longcable.cc -- setup program for the long-cable fat-tree experiment.
//
// Builds a network from a topology file, starts RDMA flows from a flow file,
// runs, and writes what happened into an output folder:
//   goodput.csv   in-order delivered bytes of every flow, sampled over time
//   flows.csv     one row per flow (paths, path delays, bytes sent/delivered, finish times, gaps); for a person,
//                 never for the harness's AI (it reads metrics.json and series.csv only)
//   ports.csv     one row per link end (bytes sent, PFC pauses, drops, headroom)
//   run_info.txt  derived values (max RTT, per-switch buffer split, ...)
//   summary.json  machine-readable result + every setting used
//   metrics.json  the measures the harness (~/project) reads: one number each, over the measured window
//   series.csv    the harness's record over time: one row every --seriesUs
//   probe.csv     only with --probe: a finer record that only listens, one row every --probe seconds (each kind of switch
//                 port's data queue, marks and pauses; each leaf's data by uplink and by incoming cable; each server's
//                 packets that arrived marked, the notices it received, and the data that arrived at its leaf's port to it)
//                 with --probePorts also each switch port's own queue, marks, pauses and data sent, after the other columns
//   probe.json    only with --probe: the same measures over the measured window
// Every setting is a command-line flag (--help lists them). Without
// --topology/--flows the program builds the fat tree and the traffic itself
// from the layout/traffic flags (and writes them out as topology.txt /
// flows.txt); with them it reads hand-written files.
//
// Modelled on HPCC's third.cc: this simulator descends from HPCC -> SimAI ->
// ns3-rdma-ooo. Topology / flow file formats:
//
//   topology:  <node_count> <switch_count> <link_count>
//              <switch id> ... (switch_count ids)
//              <a> <b> <rate_gbps> <delay_ns> <error_rate>   (link_count lines)
//   flows:     <flow_count>
//              <src_host> <dst_host> <size_bytes> <start_us>  (flow_count lines)
//
// '#' starts a comment in both files. Hosts are all non-switch nodes and must
// have exactly one link.

#include "ns3/core-module.h"
#include "ns3/error-model.h"
#include "ns3/int-header.h"
#include "ns3/internet-module.h"
#include "ns3/network-module.h"
#include "ns3/qbb-channel.h"
#include "ns3/qbb-helper.h"
#include "ns3/qbb-net-device.h"
#include "ns3/rdma-driver.h"
#include "ns3/rdma-hw.h"
#include "ns3/rdma-queue-pair.h"
#include "ns3/switch-mmu.h"
#include "ns3/switch-node.h"

#include <algorithm>
#include <tuple>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <deque>
#include <dlfcn.h>
#include <type_traits>
#include <filesystem>
#include <fstream>
#include <functional>
#include <random>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("LongCable");

// ---------------------------------------------------------------- settings
namespace
{
std::string g_topoFile, g_flowFile, g_outDir = ".";
std::string g_name = "run";
double g_simTimeMs = 100, g_sampleUs = 100, g_measureFromMs = 40;
double g_seriesUs = 1000;          // series.csv (the harness's record): one row this often
std::string g_routing = "adaptive"; // ecmp | adaptive | adaptive_short
double g_shortSlackUs = 100;       // adaptive_short: next hops whose path is at most this much longer than the shortest
uint64_t g_shortKept = 0, g_shortAll = 0; // adaptive_short: next-hop entries kept / all (run_info.txt)
// built-in 2-level fat tree (used when --topology is not given)
uint32_t g_spines = 4, g_leaves = 4, g_hostsPerLeaf = 4;
double g_hostGbps = 100, g_fabricGbps = 100;
std::string g_leafSites = "AABB", g_spineSites = "AABB"; // one site letter per leaf / spine
double g_sameSiteKm = 1, g_crossSiteKm = 1000;
std::string g_cableKm = "";       // overrides, e.g. "L0-S2=1000,L1-S0=1"
double g_hostCableM = 10, g_fiberUsPerKm = 5;
// built-in traffic (used when --flows is not given)
std::string g_traffic = "permutation";  // permutation | all_to_all | fan_in | permutation_fan_in (2026-12-30)
std::string g_trafficScope = "any";     // any | same_site | cross_site
bool g_avoidSameLeaf = true;
double g_flowSizeMb = 2000, g_startSpreadUs = 0;
uint32_t g_trafficSeed = 1;
uint32_t g_flowsInSite = 2, g_flowsCrossSite = 2, g_crossSiteReceivers = 8;   // multi_flow (2026-12-30); listed in summary.json only with it
double g_longCableUs = 100;       // summary: a cable longer than this (one-way delay) counts as long
uint32_t g_ccMode = 1;            // 0 none, 1 DCQCN, 3 HPCC, 7 TIMELY, 8 DCTCP (10 HPCC-PINT untested)
std::string g_window = "auto";    // auto | off | bdp
uint32_t g_mtu = 1000;            // payload bytes per packet
uint32_t g_pg = 3;                // priority group of the data
bool g_ackHighPrio = true;        // ACK/NACK in the never-paused queue 0
uint32_t g_rtxMode = 0;           // 0 go-back-N, 1 selective repeat
uint32_t g_reorderPkts = 0;       // 0 = reorder buffer off
double g_rtoUs = 2000;            // receiver timeout (selective repeat only)
double g_nackIntervalUs = 500;    // min gap between NACKs for the same hole
// Our fixes (faults A, B and C; see NOTES-longcable.md). The defaults keep the model as received.
std::string g_lossRecovery = "as_received"; // as_received (Jakob's model unchanged) | ours (modified by us)
double g_senderTimerMs = 67.1;   // ours: the sender's resend timer (4.096 us x 2^14); also the selective-repeat silence timer
double g_lossThresholdMs = 20;   // ours: a gap older than this is reported (route difference 10 ms + 10 ms: measured 2026-12-02)
double g_repeatMs = 20;          // ours: a report for the same gap repeats no sooner than this
std::string g_ownNotice = "no";   // with DCQCN: a marked packet that sends nothing back sends a notice of its own (2026-12-03)
double g_lossThresholdEcmpMs = 0;  // ours under ecmp: a gap older than this is reported; 0: lossThresholdMs (2026-12-03)
std::string g_holdSender = "yes"; // ours, selective repeat, reorder buffer above 0: never more in flight than it holds
std::string g_feedbackRouting = "hash"; // adaptive routings: hash (per flow, as before) | data (like data) | short (short routes)
double g_testDropFlow = -1;      // checks only: drop one data packet of this flow at its first switch
double g_testDropPkt = 0;        // which one: its index in the flow (-1 = its last packet)
bool g_testDropDone = false;
uint64_t g_testDropSeq = 0;
double g_testDropAtUs = -1, g_testRepairAtUs = -1;
uint32_t g_l2Chunk = 4000, g_l2AckInterval = 1;
// switch buffer
double g_bufferMb = 32;
std::string g_hdrmPolicy = "per_cable_capped"; // per_cable | per_cable_capped | fixed
std::string g_pfc = "on"; // ours: pause frames (PFC) on every port | off (lossy) | off_long (off on the long cables only)
double g_hdrmCapKb = 2048, g_hdrmFixedKb = 512;
uint32_t g_pfcShift = 3;
std::string g_ecn = "auto";       // auto | on | off
double g_kminKb = 400, g_kmaxKb = 1600, g_pmax = 0.2; // at 100 Gb/s, scaled by port rate
// DCQCN
double g_rateAiMbps = 5, g_rateHaiMbps = 50, g_minRateMbps = 100;
double g_rpTimerUs = 1500, g_alphaResumeUs = 55, g_ewmaGain = 1.0 / 16, g_rateDecreaseUs = 4;
uint32_t g_fastRecoveryTimes = 5;
bool g_clampTargetRate = false;
double g_rateOnFirstCnp = 1.0;
// HPCC (defaults = RdmaHw's)
double g_targetUtil = 0.95;
uint32_t g_miThresh = 5;
bool g_fastReact = true, g_multiRate = true, g_sampleFeedback = false;
uint32_t g_seed = 1;
bool g_printMmuDrops = false;
} // namespace

// ---------------------------------------------------------------- model
struct LinkSpec
{
    uint32_t a, b;
    double gbps;
    uint64_t delayNs;
    double err;
};

struct Edge
{
    uint32_t to;
    uint32_t ifIdx;   // device index on the "from" node
    uint64_t delayNs;
    uint64_t bps;
};

struct DevInfo
{
    uint32_t node, ifIdx, peer, peerIf, link;
    Ptr<QbbNetDevice> dev;
    uint64_t bps = 0, delayNs = 0;
    uint64_t txBytes = 0;
    uint32_t pauseCount = 0;
    uint64_t pausedNs = 0;
    int64_t pausedSince = -1;
    uint64_t hdrmGiven = 0, hdrmNeeded = 0; // switch ingress ports only
};

struct Flow
{
    uint32_t src, dst;
    uint64_t size;
    double startUs;
    uint16_t sport, dport;
    uint32_t srcIp, dstIp;
    uint64_t minDelayNs = 0, maxDelayNs = 0, nPaths = 0;
    uint32_t hops = 0;
    uint64_t rttNs = 0, bdpBytes = 0;
    uint32_t win = 0;
    bool started = false;
    Ptr<RdmaRxQueuePair> rx;
    Ptr<RdmaQueuePair> qp;
    uint64_t txPkts = 0, txWireBytes = 0;
    uint64_t maxSent = 0; // highest byte ever handed to the wire (new data; resends stay below it)
    uint64_t fbPkts = 0, fbLong = 0; // its feedback: packets, and long cables they crossed (switch egress)
    double dataDoneUs = -1, qpDoneUs = -1;
};

namespace
{
std::vector<Ptr<Node>> g_nodes;
std::vector<bool> g_isSwitch;
std::vector<LinkSpec> g_links;
std::vector<std::vector<Edge>> g_adj;
std::vector<DevInfo> g_devs;
std::map<std::pair<uint32_t, uint32_t>, uint32_t> g_devIndex; // (node, ifIdx) -> g_devs index
std::vector<Flow> g_flows;
std::unordered_map<RdmaQueuePair*, uint32_t> g_qpToFlow;
std::unordered_map<uint64_t, uint32_t> g_flowKey; // (src,dst,sport) -> flow
std::unordered_map<uint64_t, uint32_t> g_fbFlow;  // (data sender ip, data receiver ip) -> flow, for its feedback
uint64_t g_longNsCut = 0;                         // a cable with a longer one-way delay is long
FILE* g_goodput = nullptr;
uint32_t g_maxDataPkt = 0;
std::chrono::steady_clock::time_point g_wallStart;
uint64_t g_maxRttNs = 0;
// per destination host: per node min/max delay, paths, hops (filled by routing)
std::vector<std::vector<uint64_t>> g_minD, g_maxD, g_nPaths;
std::vector<std::vector<uint32_t>> g_dist;
std::vector<uint32_t> g_hostIndex; // node id -> index into g_minD etc. (hosts only)
std::vector<std::vector<uint32_t>> g_minLong;  // fewest long cables on any shortest path
std::vector<char> g_site;          // site letter per node (0 = unknown: hand-written topology)
std::vector<int64_t> g_hostLeaf;   // switch a host hangs off (-1 for switches)
std::vector<std::pair<double, uint64_t>> g_totalSamples; // (time us, total delivered bytes)
std::vector<uint64_t> g_deliveredAtWindow;
// the harness's measures and record (metrics.json, series.csv)
std::vector<char> g_flowCross;     // per flow: 1 = between sites (a path must use a long cable), 0 = within a site
std::ofstream g_series;
double g_lastSeriesUs = 0;
uint64_t g_lastSeriesAll = 0, g_lastSeriesLocal = 0, g_lastSeriesCross = 0, g_lastSeriesSent = 0;
std::vector<uint64_t> g_pausedNsAtWindow, g_txPktsAtWindow, g_newPktsAtWindow;
uint64_t g_dropsAtWindow = 0;
// ---------------------------------------------------------------- probe (--probe)
// A finer record that only listens (2026-12-03, ~/project plans/2026-12-03-self-incast-plan.md, step 2): trace sinks on the switch
// ports (QbbEnqueue, QbbDequeue), a hook told of each mark after it is set (SwitchNode::s_markHook), the pause times this program
// keeps anyway (OnPfc), and counters the cards keep anyway (the sender's RdmaHw::qp_cnp, the receiver's m_ecn_source.qfb), read by
// events that change nothing and draw no random number. Without --probe none of it exists.
double g_probeS = 0; // --probe: seconds between two rows of probe.csv (0: no probe)
// --probePorts (2026-12-13, ~/project plans/2026-12-12-measurement-design.md, B): with --probe, also each switch port's own columns, after
// all the others (the columns before them stay as they are, byte for byte): <port>_qmax_kb (the most data bytes queued in it during the
// step, KB), <port>_marked (its data packets marked there during the step, a count), <port>_paused (the share of the step it was told to
// pause; none for a leaf's port to a server: a server sends no pause), <port>_gbps (the data that left its queue during the step, Gb/s).
// A port is named <switch>_<peer>: L<j> leaf j, S<k> spine k (as the probe numbers them), h<n> server n; L2_S1 is leaf 2's port to spine 1.
bool g_probePorts = false;
const int PROBE_KINDS = 5;
const char* const PROBE_KIND[PROBE_KINDS] = {"to_server", "up_short", "up_long", "down_short", "down_long"};
const int64_t PROBE_TICK_NS = 50000; // the cards' counters are read at least this often (the receiver's counts in 16 bits)
struct ProbePort
{
    int kind = -1;                 // PROBE_KIND index (-1: not counted)
    int leaf = -1;                 // a leaf's port: that leaf's index
    int spine = -1;                // a leaf's port to a spine: that spine's index (2026-12-04)
    SwitchMmu* mmu = nullptr;
    uint32_t ifIdx = 0;
    uint64_t q = 0;                // data bytes queued now (queues 1 to 7, as series.csv's max_queue_kb)
    int64_t tLast = 0;             // when q last changed or was read (ns)
    double area = 0;               // queued bytes x ns over the current step
    uint64_t qmax = 0;             // the most bytes queued during the current step
    uint64_t pkts = 0, marked = 0; // data packets that left during the step, and of them those marked here
    uint64_t pausedLast = 0;       // ns paused up to the last row
    uint64_t bytes = 0;            // --probePorts: data bytes that left the queue during the step
    uint64_t rowQmax = 0, rowMarked = 0, rowBytes = 0; // --probePorts: the step just ended, kept for its columns
    double rowPaused = 0;
    std::string name;              // --probePorts: <switch>_<peer>
};
struct ProbeLeaf
{
    uint64_t upShort = 0, upLong = 0, inShort = 0, inLong = 0; // data bytes
};
struct ProbeServer
{
    uint64_t marked = 0, notices = 0;
    uint64_t in = 0; // data bytes that entered the queue of its leaf's port to it
};
struct ProbeKindSum
{
    uint64_t qmax = 0, pkts = 0, marked = 0;
    double area = 0, pausedNs = 0;
};
std::vector<ProbePort> g_probePort;          // by g_devs index
std::vector<std::vector<int32_t>> g_probeAt; // [switch node][ifIdx] -> g_devs index (-1: none)
std::vector<ProbeLeaf> g_probeLeaf, g_probeLeafSum;
// each leaf's data on each of its uplinks, not only the sums by kind of cable (2026-12-04, the operator: "add each leaf's rate per
// uplink"): [leaf][spine] data bytes that entered the queue of that leaf's port to that spine; spines numbered as the switches that are
// not leaves, in the order of their node ids (the generated fat tree: spine0, spine1, ... as in topology.txt and --spineSites)
uint32_t g_probeSpines = 0;
std::vector<std::vector<uint64_t>> g_probeUp, g_probeUpSum;
std::vector<ProbeServer> g_probeServer, g_probeServerSum; // by node id (servers only)
std::vector<RdmaHw*> g_probeSenderHw;                     // per flow
std::vector<uint64_t> g_probeQpKey;                       // per flow: its queue pair's key at the sender
std::vector<uint16_t> g_probeQfbLast;                     // per flow: the receiver's count of marked arrivals at the last read
std::vector<uint32_t> g_probeCnpLast;                     // per flow: the sender's count of notices at the last read
ProbeKindSum g_probeKindSum[PROBE_KINDS];
uint32_t g_probeKindPorts[PROBE_KINDS] = {0, 0, 0, 0, 0};
int64_t g_probeLastNs = 0, g_probeFromNs = -1, g_probeToNs = -1;
uint32_t g_probeLeaves = 0;
std::ofstream g_probe;
std::vector<int32_t> g_probePortOrder; // --probePorts: the switch ports in the order of their columns (each leaf: to its servers, to the spines; then each spine)

struct Setting
{
    std::string name;
    std::function<std::string()> json;
};
std::vector<Setting> g_settings;
} // namespace

static std::string
JsonStr(const std::string& v)
{
    std::string o = "\"";
    for (char c : v)
    {
        if (c == '"' || c == '\\')
            o += '\\';
        o += c;
    }
    return o + "\"";
}

static std::string
JsonLit(const std::string& v)
{
    return JsonStr(v);
}

static std::string
JsonLit(bool v)
{
    return v ? "true" : "false";
}

static std::string
JsonLit(double v)
{
    std::ostringstream o;
    o.precision(10);
    o << v;
    return o.str();
}

static std::string
JsonLit(uint32_t v)
{
    return std::to_string(v);
}

// Registers a command-line flag and remembers it for summary.json.
template <typename T>
static void
Flag(CommandLine& cmd, const std::string& name, const std::string& help, T& var)
{
    cmd.AddValue(name, help, var);
    g_settings.push_back({name, [&var]() { return JsonLit(var); }});
}

static Time
SimEnd()
{
    return NanoSeconds((uint64_t)llround(g_simTimeMs * 1e6));
}

static uint32_t
NodeIp(uint32_t id)
{
    return 0x0b000001 + ((id / 256) * 0x00010000) + ((id % 256) * 0x00000100);
}

static uint64_t
FlowKey(uint32_t src, uint32_t dst, uint16_t sport)
{
    return ((uint64_t)src << 40) | ((uint64_t)dst << 16) | sport;
}

[[noreturn]] static void
Fail(const std::string& msg)
{
    std::cerr << "longcable: ERROR: " << msg << std::endl;
    exit(2);
}

// A switch as a person names it: leaf L<k> / spine S<k> in the built-in fat tree (servers first, then the
// leaves, then the spines), else its node id.
static std::string
SwitchName(uint32_t node)
{
    uint32_t H = g_leaves * g_hostsPerLeaf;
    if (!g_site.empty() && node >= H && node < H + g_leaves)
        return "leaf L" + std::to_string(node - H) + " (node " + std::to_string(node) + ")";
    if (!g_site.empty() && node >= H + g_leaves && node < H + g_leaves + g_spines)
        return "spine S" + std::to_string(node - H - g_leaves) + " (node " + std::to_string(node) + ")";
    return "switch " + std::to_string(node);
}

// Reads a whitespace-separated file, dropping '#' comments.
static std::istringstream
ReadTokens(const std::string& path)
{
    std::ifstream in(path);
    if (!in)
        Fail("cannot open " + path);
    std::string line, all;
    while (std::getline(in, line))
    {
        auto h = line.find('#');
        if (h != std::string::npos)
            line.resize(h);
        all += line + "\n";
    }
    return std::istringstream(all);
}

// ---------------------------------------------------------------- callbacks
static void
NoOp()
{
}

static void
OnPhyTx(uint32_t d, Ptr<const Packet> p)
{
    g_devs[d].txBytes += p->GetSize();
}

static void
OnPfc(uint32_t d, uint32_t type)
{
    DevInfo& di = g_devs[d];
    int64_t now = Simulator::Now().GetNanoSeconds();
    if (type == 1)
    { // this device's egress was paused by its neighbour
        di.pauseCount++;
        if (di.pausedSince < 0)
            di.pausedSince = now;
    }
    else if (di.pausedSince >= 0)
    {
        di.pausedNs += now - di.pausedSince;
        di.pausedSince = -1;
    }
}

static void
OnQpDequeue(Ptr<const Packet> p, Ptr<RdmaQueuePair> qp)
{
    uint32_t idx;
    auto it = g_qpToFlow.find(PeekPointer(qp));
    if (it != g_qpToFlow.end())
        idx = it->second;
    else
    { // first packet: AddQueuePair sends it before StartFlow can register the qp
        uint32_t src = (qp->sip.Get() >> 8) & 0xffff, dst = (qp->dip.Get() >> 8) & 0xffff;
        auto k = g_flowKey.find(FlowKey(src, dst, qp->sport));
        if (k == g_flowKey.end())
            return;
        idx = k->second;
        g_qpToFlow[PeekPointer(qp)] = idx;
    }
    Flow& f = g_flows[idx];
    f.txPkts++;
    f.txWireBytes += p->GetSize();
    f.maxSent = std::max(f.maxSent, qp->snd_nxt); // go-back-N rewinds snd_nxt; the max does not
    g_maxDataPkt = std::max(g_maxDataPkt, p->GetSize());
}

static void
OnQpComplete(Ptr<RdmaQueuePair> q)
{
    uint32_t src = (q->sip.Get() >> 8) & 0xffff, dst = (q->dip.Get() >> 8) & 0xffff;
    auto it = g_flowKey.find(FlowKey(src, dst, q->sport));
    if (it != g_flowKey.end())
        g_flows[it->second].qpDoneUs = Simulator::Now().GetNanoSeconds() / 1000.0;
}

static void InstrOnDone(uint32_t f); // --instrument (below): the receiver has all of the flow's data

static void
OnRxDataComplete(uint32_t sip, uint32_t dip, uint16_t sport, uint16_t dport)
{
    auto it = g_flowKey.find(FlowKey((sip >> 8) & 0xffff, (dip >> 8) & 0xffff, sport));
    if (it != g_flowKey.end())
    {
        g_flows[it->second].dataDoneUs = Simulator::Now().GetNanoSeconds() / 1000.0;
        InstrOnDone(it->second);
    }
}

// Every packet a switch forwards (SwitchNode::s_forwardHook): for feedback (ACK 0xFC, NACK 0xFD),
// count the packet at its first switch and each long cable it leaves a switch on, per flow.
static void
OnForward(uint32_t node, uint32_t inIf, uint32_t outIf, const CustomHeader& ch)
{
    if (ch.l3Prot != 0xFC && ch.l3Prot != 0xFD)
        return;
    // feedback goes from the data receiver (sip) back to the data sender (dip)
    auto fl = g_fbFlow.find(((uint64_t)ch.dip << 32) | ch.sip);
    if (fl == g_fbFlow.end())
        return;
    Flow& f = g_flows[fl->second];
    auto in = g_devIndex.find({node, inIf});
    if (in != g_devIndex.end() && !g_isSwitch[g_devs[in->second].peer])
        f.fbPkts++;
    auto out = g_devIndex.find({node, outIf});
    if (out != g_devIndex.end() && g_devs[out->second].delayNs > g_longNsCut)
        f.fbLong++;
}

// Checks only (--testDropFlow): drop one data packet of a flow at its first switch, once, and note
// when the receiver's in-order point passes it.
static void
TestDropWatch()
{
    const Flow& f = g_flows[(size_t)g_testDropFlow];
    if (f.rx && f.rx->ReceiverNextExpectedSeq > g_testDropSeq)
    {
        g_testRepairAtUs = Simulator::Now().GetNanoSeconds() / 1000.0;
        return;
    }
    Simulator::Schedule(MicroSeconds(50), &TestDropWatch);
}

static bool
OnTestDrop(uint32_t node, const CustomHeader& ch)
{
    if (g_testDropDone || ch.l3Prot != 0x11)
        return false;
    const Flow& f = g_flows[(size_t)g_testDropFlow];
    if (ch.sip != f.srcIp || ch.dip != f.dstIp || (int64_t)node != g_hostLeaf[f.src])
        return false;
    uint64_t last = ((f.size + g_mtu - 1) / g_mtu - 1) * g_mtu;
    uint64_t target = g_testDropPkt >= 0 ? (uint64_t)g_testDropPkt * g_mtu : last;
    if (ch.udp.seq != target)
        return false;
    g_testDropDone = true;
    g_testDropSeq = target;
    g_testDropAtUs = Simulator::Now().GetNanoSeconds() / 1000.0;
    Simulator::Schedule(MicroSeconds(50), &TestDropWatch);
    return true;
}

static void
StartFlow(uint32_t i)
{
    Flow& f = g_flows[i];
    Ptr<RdmaDriver> sdrv = g_nodes[f.src]->GetObject<RdmaDriver>();
    Ptr<RdmaHw> dhw = g_nodes[f.dst]->GetObject<RdmaDriver>()->m_rdma;
    // Receiver side first, so its data-delivery completion can be detected.
    dhw->RegisterExpectedRx(f.dstIp, f.srcIp, f.dport, f.sport, g_pg, f.size);
    f.rx = dhw->GetRxQp(f.dstIp, f.srcIp, f.dport, f.sport, g_pg, false);
    sdrv->AddQueuePair(f.src,
                       f.dst,
                       i,
                       f.size,
                       g_pg,
                       Ipv4Address(f.srcIp),
                       Ipv4Address(f.dstIp),
                       f.sport,
                       f.dport,
                       f.win,
                       f.rttNs,
                       MakeCallback(&NoOp),
                       MakeCallback(&NoOp));
    f.qp = sdrv->m_rdma->GetQp(f.dstIp, f.sport, g_pg);
    if (f.qp)
        g_qpToFlow[PeekPointer(f.qp)] = i;
    f.started = true;
}

static void
Sample()
{
    fprintf(g_goodput, "%.3f", Simulator::Now().GetNanoSeconds() / 1000.0);
    uint64_t total = 0;
    for (auto& f : g_flows)
    {
        uint64_t d = f.rx ? f.rx->ReceiverNextExpectedSeq : 0;
        total += d;
        fprintf(g_goodput, ",%lu", (unsigned long)d);
    }
    fprintf(g_goodput, "\n");
    g_totalSamples.push_back({Simulator::Now().GetNanoSeconds() / 1000.0, total});
    Time step = NanoSeconds((uint64_t)llround(g_sampleUs * 1000));
    if (Simulator::Now() + step <= SimEnd())
        Simulator::Schedule(step, &Sample);
}

// packets dropped so far in every switch (admission refused: no buffer left)
static uint64_t
TotalDrops()
{
    uint64_t n = 0;
    for (auto& di : g_devs)
        if (g_isSwitch[di.node])
            n += DynamicCast<SwitchNode>(g_nodes[di.node])->m_dropAdmissionPkts[di.ifIdx];
    return n;
}

// 0 = a server's cable, 1 = a short leaf-spine cable, 2 = a long one (one-way delay above --longCableUs)
static int
CableKind(const DevInfo& di)
{
    if (!g_isSwitch[di.node] || !g_isSwitch[di.peer])
        return 0;
    return di.delayNs > (uint64_t)llround(g_longCableUs * 1000) ? 2 : 1;
}

static void
SnapshotWindowStart()
{
    g_deliveredAtWindow.clear();
    for (auto& f : g_flows)
        g_deliveredAtWindow.push_back(f.rx ? f.rx->ReceiverNextExpectedSeq : 0);
    // the true gaps (max_gap_*_pkts) count over the measured part only
    for (auto& f : g_flows)
        if (f.rx)
            f.rx->m_maxGapPkts = 0;
    // the harness's measures count from here: pauses, packets sent and resent, drops
    int64_t now = Simulator::Now().GetNanoSeconds();
    g_pausedNsAtWindow.clear();
    for (auto& di : g_devs)
        g_pausedNsAtWindow.push_back(di.pausedNs + (di.pausedSince >= 0 ? now - di.pausedSince : 0));
    g_txPktsAtWindow.clear();
    g_newPktsAtWindow.clear();
    for (auto& f : g_flows)
    {
        g_txPktsAtWindow.push_back(f.txPkts);
        g_newPktsAtWindow.push_back((f.maxSent + g_mtu - 1) / g_mtu);
    }
    g_dropsAtWindow = TotalDrops();
}

// one row of series.csv: rates over the step that ends now, drops so far, the share of port ends paused now by
// cable kind, and the longest data queue in any switch port now
static void
SeriesSample()
{
    double nowUs = Simulator::Now().GetNanoSeconds() / 1000.0;
    uint64_t all = 0, loc = 0, cro = 0, sent = 0;
    for (size_t i = 0; i < g_flows.size(); i++)
    {
        uint64_t d = g_flows[i].rx ? g_flows[i].rx->ReceiverNextExpectedSeq : 0;
        all += d;
        (g_flowCross[i] ? cro : loc) += d;
        sent += g_flows[i].txPkts;
    }
    double dt = (nowUs - g_lastSeriesUs) / 1e6;
    auto gbps = [&](uint64_t a, uint64_t b) { return dt > 0 ? (a - b) * 8.0 / dt / 1e9 : 0.0; };
    uint32_t ends[3] = {0, 0, 0}, paused[3] = {0, 0, 0};
    uint64_t qmax = 0;
    for (auto& di : g_devs)
    {
        int k = CableKind(di);
        ends[k]++;
        paused[k] += di.pausedSince >= 0;
        if (g_isSwitch[di.node])
        {
            Ptr<SwitchNode> sw = DynamicCast<SwitchNode>(g_nodes[di.node]);
            uint64_t q = 0;
            for (uint32_t c = 1; c < SwitchMmu::qCnt; c++)
                q += sw->m_mmu->egress_bytes[di.ifIdx][c];
            qmax = std::max(qmax, q);
        }
    }
    auto share = [&](int k) { return ends[k] ? (double)paused[k] / ends[k] : 0.0; };
    if (nowUs > 0) // the row at t = 0 has no step before it
        g_series << nowUs / 1e6 << "," << gbps(all, g_lastSeriesAll) << "," << gbps(loc, g_lastSeriesLocal) << ","
                 << gbps(cro, g_lastSeriesCross) << "," << (dt > 0 ? (sent - g_lastSeriesSent) * (double)g_mtu * 8 / dt / 1e9 : 0.0)
                 << "," << TotalDrops() << "," << share(2) << "," << share(1) << "," << share(0) << "," << qmax / 1024.0 << "\n";
    g_lastSeriesUs = nowUs;
    g_lastSeriesAll = all;
    g_lastSeriesLocal = loc;
    g_lastSeriesCross = cro;
    g_lastSeriesSent = sent;
    Time step = NanoSeconds((uint64_t)llround(g_seriesUs * 1000));
    if (Simulator::Now() + step <= SimEnd())
        Simulator::Schedule(step, &SeriesSample);
}

// ---------------------------------------------------------------- probe (--probe): see its globals
static void
ProbeQueueChanged(ProbePort& pp)
{
    int64_t now = Simulator::Now().GetNanoSeconds();
    pp.area += (double)pp.q * (double)(now - pp.tLast);
    pp.tLast = now;
    uint64_t q = 0;
    for (uint32_t c = 1; c < SwitchMmu::qCnt; c++)
        q += pp.mmu->egress_bytes[pp.ifIdx][c];
    pp.q = q;
    pp.qmax = std::max(pp.qmax, q);
}

// a data packet entered a switch port's queue (the switch has counted it already)
static void
OnProbeEnqueue(uint32_t d, Ptr<const Packet> p, uint32_t qIndex)
{
    if (qIndex == 0)
        return;
    ProbePort& pp = g_probePort[d];
    ProbeQueueChanged(pp);
    if (pp.kind == 1 || pp.kind == 2) // a leaf's uplink: what the leaf routed onto it
    {
        (pp.kind == 1 ? g_probeLeaf[pp.leaf].upShort : g_probeLeaf[pp.leaf].upLong) += p->GetSize();
        if (pp.spine >= 0)
            g_probeUp[pp.leaf][pp.spine] += p->GetSize();
    }
    else if (pp.kind == 0) // a leaf's port to a server: all of it for that server, and by the cable the packet came in on
    {
        g_probeServer[g_devs[d].peer].in += p->GetSize();
        FlowIdTag t;
        if (!p->PeekPacketTag(t))
            return;
        const auto& at = g_probeAt[g_devs[d].node];
        uint32_t in = t.GetFlowId();
        int k = in < at.size() && at[in] >= 0 ? CableKind(g_devs[at[in]]) : 0;
        if (k == 1)
            g_probeLeaf[pp.leaf].inShort += p->GetSize();
        else if (k == 2)
            g_probeLeaf[pp.leaf].inLong += p->GetSize();
    }
}

// a data packet left a switch port's queue (the switch has counted it, and marked it or not, already)
static void
OnProbeDequeue(uint32_t d, Ptr<const Packet> p, uint32_t qIndex)
{
    if (qIndex == 0)
        return;
    ProbePort& pp = g_probePort[d];
    ProbeQueueChanged(pp);
    pp.pkts++;
    pp.bytes += p->GetSize();
}

static void
OnProbeMark(uint32_t node, uint32_t ifIdx)
{
    const auto& at = g_probeAt[node];
    if (ifIdx < at.size() && at[ifIdx] >= 0)
        g_probePort[at[ifIdx]].marked++;
}

// the cards' counters: marked data packets each receiver got, notices each sender got (per flow, credited to its sender)
static void
ProbeReadCards()
{
    for (uint32_t i = 0; i < g_flows.size(); i++)
    {
        const Flow& f = g_flows[i];
        if (f.rx)
        {
            uint16_t v = f.rx->m_ecn_source.qfb;
            g_probeServer[f.src].marked += (uint16_t)(v - g_probeQfbLast[i]);
            g_probeQfbLast[i] = v;
        }
        const auto& cnp = g_probeSenderHw[i]->qp_cnp;
        auto it = cnp.find(g_probeQpKey[i]);
        uint32_t v = it == cnp.end() ? 0 : it->second;
        g_probeServer[f.src].notices += v - g_probeCnpLast[i];
        g_probeCnpLast[i] = v;
    }
}

static void
ProbeTick()
{
    ProbeReadCards();
    Time tick = NanoSeconds(PROBE_TICK_NS);
    if (Simulator::Now() + tick <= SimEnd())
        Simulator::Schedule(tick, &ProbeTick);
}

static std::string
ProbeNum(double v)
{
    char b[40];
    snprintf(b, sizeof b, "%.6g", v);
    return b;
}

// one row of probe.csv: the step that ends now
static void
ProbeSample()
{
    int64_t now = Simulator::Now().GetNanoSeconds();
    double stepNs = (double)(now - g_probeLastNs);
    if (!(stepNs > 0))
        return;
    ProbeReadCards();
    uint64_t qmax[PROBE_KINDS] = {}, pkts[PROBE_KINDS] = {}, marked[PROBE_KINDS] = {};
    double area[PROBE_KINDS] = {}, paused[PROBE_KINDS] = {};
    for (uint32_t d = 0; d < g_probePort.size(); d++)
    {
        ProbePort& pp = g_probePort[d];
        if (pp.kind < 0)
            continue;
        int k = pp.kind;
        pp.area += (double)pp.q * (double)(now - pp.tLast);
        pp.tLast = now;
        qmax[k] = std::max(qmax[k], pp.qmax);
        area[k] += pp.area;
        pkts[k] += pp.pkts;
        marked[k] += pp.marked;
        const DevInfo& di = g_devs[d];
        uint64_t cur = di.pausedNs + (di.pausedSince >= 0 ? (uint64_t)(now - di.pausedSince) : 0);
        paused[k] += (double)(cur - pp.pausedLast);
        pp.rowQmax = pp.qmax;
        pp.rowMarked = pp.marked;
        pp.rowBytes = pp.bytes;
        pp.rowPaused = (double)(cur - pp.pausedLast);
        pp.bytes = 0;
        pp.pausedLast = cur;
        pp.area = 0;
        pp.qmax = pp.q;
        pp.pkts = pp.marked = 0;
    }
    bool measured = g_probeLastNs >= (int64_t)llround(g_measureFromMs * 1e6); // the step lies in the measured window
    if (measured)
    {
        if (g_probeFromNs < 0)
            g_probeFromNs = g_probeLastNs;
        g_probeToNs = now;
    }
    char t[40];
    snprintf(t, sizeof t, "%.9g", now / 1e9);
    std::string row = t;
    for (int k = 0; k < PROBE_KINDS; k++)
    {
        uint32_t n = g_probeKindPorts[k];
        row += "," + ProbeNum(qmax[k] / 1024.0) + "," + ProbeNum(n ? area[k] / (stepNs * n) / 1024.0 : 0) + "," +
               ProbeNum(pkts[k] ? (double)marked[k] / pkts[k] : 0);
        if (k > 0) // servers' cards never send pause frames: a leaf's port to a server is never paused
            row += "," + ProbeNum(n ? paused[k] / (stepNs * n) : 0);
        if (measured)
        {
            ProbeKindSum& s = g_probeKindSum[k];
            s.qmax = std::max(s.qmax, qmax[k]);
            s.area += area[k];
            s.pkts += pkts[k];
            s.marked += marked[k];
            s.pausedNs += paused[k];
        }
    }
    for (uint32_t j = 0; j < g_probeLeaves; j++)
    {
        ProbeLeaf& l = g_probeLeaf[j];
        row += "," + ProbeNum(l.upShort * 8.0 / stepNs) + "," + ProbeNum(l.upLong * 8.0 / stepNs) + "," +
               ProbeNum(l.inShort * 8.0 / stepNs) + "," + ProbeNum(l.inLong * 8.0 / stepNs); // bytes x 8 / ns = Gb/s
        if (measured)
        {
            ProbeLeaf& s = g_probeLeafSum[j];
            s.upShort += l.upShort;
            s.upLong += l.upLong;
            s.inShort += l.inShort;
            s.inLong += l.inLong;
        }
        l = ProbeLeaf();
        for (uint32_t k = 0; k < g_probeSpines; k++)
        {
            uint64_t& b = g_probeUp[j][k];
            row += "," + ProbeNum(b * 8.0 / stepNs);
            if (measured)
                g_probeUpSum[j][k] += b;
            b = 0;
        }
    }
    for (uint32_t n = 0; n < g_nodes.size(); n++)
    {
        if (g_isSwitch[n])
            continue;
        ProbeServer& s = g_probeServer[n];
        row += "," + std::to_string(s.marked) + "," + std::to_string(s.notices) + "," + ProbeNum(s.in * 8.0 / stepNs);
        if (measured)
        {
            g_probeServerSum[n].marked += s.marked;
            g_probeServerSum[n].notices += s.notices;
            g_probeServerSum[n].in += s.in;
        }
        s = ProbeServer();
    }
    for (int32_t d : g_probePortOrder) // --probePorts: each switch port's own columns (empty without it)
    {
        const ProbePort& pp = g_probePort[d];
        row += "," + ProbeNum(pp.rowQmax / 1024.0) + "," + std::to_string(pp.rowMarked);
        if (pp.kind > 0)
            row += "," + ProbeNum(pp.rowPaused / stepNs);
        row += "," + ProbeNum(pp.rowBytes * 8.0 / stepNs);
    }
    g_probe << row << "\n";
    g_probeLastNs = now;
    Time step = NanoSeconds((uint64_t)llround(g_probeS * 1e9));
    if (Simulator::Now() + step <= SimEnd())
        Simulator::Schedule(step, &ProbeSample);
}

// after the network, the flows and the routes are set up, before the simulation runs
static void
ProbeStart()
{
    std::vector<char> isLeaf(g_nodes.size(), 0); // a leaf: a switch with a server's cable
    for (auto& di : g_devs)
        if (!g_isSwitch[di.node] && g_isSwitch[di.peer])
            isLeaf[di.peer] = 1;
    std::vector<int> leafIdx(g_nodes.size(), -1);
    for (uint32_t n = 0; n < g_nodes.size(); n++)
        if (isLeaf[n])
            leafIdx[n] = g_probeLeaves++;
    std::vector<int> spineIdx(g_nodes.size(), -1); // a spine: a switch that is not a leaf
    for (uint32_t n = 0; n < g_nodes.size(); n++)
        if (g_isSwitch[n] && !isLeaf[n])
            spineIdx[n] = g_probeSpines++;
    g_probePort.assign(g_devs.size(), ProbePort());
    g_probeAt.assign(g_nodes.size(), {});
    for (uint32_t d = 0; d < g_devs.size(); d++)
    {
        const DevInfo& di = g_devs[d];
        if (!g_isSwitch[di.node])
            continue;
        ProbePort& pp = g_probePort[d];
        int ck = CableKind(di);
        if (isLeaf[di.node])
            pp.kind = !g_isSwitch[di.peer] ? 0 : ck == 2 ? 2 : 1;
        else if (isLeaf[di.peer])
            pp.kind = ck == 2 ? 4 : 3;
        pp.leaf = leafIdx[di.node];
        if (pp.kind == 1 || pp.kind == 2)
            pp.spine = spineIdx[di.peer];
        pp.mmu = PeekPointer(DynamicCast<SwitchNode>(g_nodes[di.node])->m_mmu);
        pp.ifIdx = di.ifIdx;
        auto& at = g_probeAt[di.node];
        if (at.size() <= di.ifIdx)
            at.resize(di.ifIdx + 1, -1);
        at[di.ifIdx] = (int32_t)d;
        if (pp.kind < 0)
            continue;
        g_probeKindPorts[pp.kind]++;
        di.dev->TraceConnectWithoutContext("QbbEnqueue", MakeBoundCallback(&OnProbeEnqueue, d));
        di.dev->TraceConnectWithoutContext("QbbDequeue", MakeBoundCallback(&OnProbeDequeue, d));
    }
    g_probeLeaf.assign(g_probeLeaves, ProbeLeaf());
    g_probeLeafSum = g_probeLeaf;
    g_probeUp.assign(g_probeLeaves, std::vector<uint64_t>(g_probeSpines, 0));
    g_probeUpSum = g_probeUp;
    g_probeServer.assign(g_nodes.size(), ProbeServer());
    g_probeServerSum = g_probeServer;
    for (const Flow& f : g_flows)
    {
        g_probeSenderHw.push_back(PeekPointer(g_nodes[f.src]->GetObject<RdmaDriver>()->m_rdma));
        g_probeQpKey.push_back(RdmaHw::GetQpKey(f.dstIp, f.sport, g_pg));
    }
    g_probeQfbLast.assign(g_flows.size(), 0);
    g_probeCnpLast.assign(g_flows.size(), 0);
    SwitchNode::s_markHook = MakeCallback(&OnProbeMark);
    g_probe.open(g_outDir + "/probe.csv");
    if (!g_probe)
        Fail("cannot write probe.csv into --out " + g_outDir);
    g_probe << "t";
    for (int k = 0; k < PROBE_KINDS; k++)
        g_probe << "," << PROBE_KIND[k] << "_qmax_kb," << PROBE_KIND[k] << "_qmean_kb," << PROBE_KIND[k] << "_marked"
                << (k > 0 ? std::string(",") + PROBE_KIND[k] + "_paused" : std::string());
    for (uint32_t j = 0; j < g_probeLeaves; j++)
    {
        g_probe << ",leaf" << j << "_up_short_gbps,leaf" << j << "_up_long_gbps,leaf" << j << "_in_short_gbps,leaf" << j
                << "_in_long_gbps";
        for (uint32_t k = 0; k < g_probeSpines; k++)
            g_probe << ",leaf" << j << "_up_spine" << k << "_gbps";
    }
    for (uint32_t n = 0; n < g_nodes.size(); n++)
        if (!g_isSwitch[n])
            g_probe << ",server" << n << "_marked,server" << n << "_notices,server" << n << "_in_gbps";
    if (g_probePorts)
    {
        auto nm = [&](uint32_t n) { return !g_isSwitch[n] ? "h" + std::to_string(n) : leafIdx[n] >= 0 ? "L" + std::to_string(leafIdx[n]) : "S" + std::to_string(spineIdx[n]); };
        std::vector<std::pair<std::tuple<int, int, int>, int32_t>> order; // (the switch: leaves first, then spines; its peer: servers first; the peer's index)
        for (uint32_t d = 0; d < g_devs.size(); d++)
        {
            const DevInfo& di = g_devs[d];
            if (!g_isSwitch[di.node] || g_probePort[d].kind < 0)
                continue;
            bool leaf = leafIdx[di.node] >= 0;
            int peer = !g_isSwitch[di.peer] ? (int)di.peer : leafIdx[di.peer] >= 0 ? leafIdx[di.peer] : spineIdx[di.peer];
            order.push_back({{leaf ? 0 : 1, (leaf ? leafIdx[di.node] : spineIdx[di.node]) * 1000000 + (!g_isSwitch[di.peer] ? 0 : 1), peer}, (int32_t)d});
            g_probePort[d].name = nm(di.node) + "_" + nm(di.peer);
        }
        std::sort(order.begin(), order.end());
        for (auto& o : order)
        {
            const ProbePort& pp = g_probePort[o.second];
            g_probePortOrder.push_back(o.second);
            g_probe << "," << pp.name << "_qmax_kb," << pp.name << "_marked" << (pp.kind > 0 ? "," + pp.name + "_paused" : std::string()) << "," << pp.name << "_gbps";
        }
    }
    g_probe << "\n";
    Simulator::Schedule(NanoSeconds((uint64_t)llround(g_probeS * 1e9)), &ProbeSample);
    if (g_probeS * 1e9 > PROBE_TICK_NS)
        Simulator::Schedule(NanoSeconds(PROBE_TICK_NS), &ProbeTick);
}

// after the simulation: the last row (the step that ends when it stops; an event at the stop time itself does not run), probe.json
static void
ProbeFinish()
{
    if (g_probeLastNs < SimEnd().GetNanoSeconds())
        ProbeSample();
    g_probe.close();
    double durNs = g_probeFromNs >= 0 ? (double)(g_probeToNs - g_probeFromNs) : 0;
    auto rate = [&](uint64_t bytes) { return durNs > 0 ? JsonLit(bytes * 8.0 / durNs) : std::string("null"); };
    std::ofstream o(g_outDir + "/probe.json");
    o << "{\n  \"step_s\": " << JsonLit(g_probeS) << ",\n  \"from_s\": "
      << (g_probeFromNs >= 0 ? JsonLit(g_probeFromNs / 1e9) : std::string("null"))
      << ",\n  \"to_s\": " << (g_probeFromNs >= 0 ? JsonLit(g_probeToNs / 1e9) : std::string("null")) << ",\n  \"ports\": {";
    for (int k = 0; k < PROBE_KINDS; k++)
    {
        const ProbeKindSum& s = g_probeKindSum[k];
        uint32_t n = g_probeKindPorts[k];
        o << (k ? "," : "") << "\n    \"" << PROBE_KIND[k] << "\": {\"ports\": " << n
          << ", \"qmax_kb\": " << JsonLit(s.qmax / 1024.0)
          << ", \"qmean_kb\": " << (n && durNs > 0 ? JsonLit(s.area / (durNs * n) / 1024.0) : std::string("null"))
          << ", \"data_pkts\": " << s.pkts << ", \"marked_pkts\": " << s.marked
          << ", \"marked\": " << (s.pkts ? JsonLit((double)s.marked / s.pkts) : std::string("null"));
        if (k > 0)
            o << ", \"paused\": " << (n && durNs > 0 ? JsonLit(s.pausedNs / (durNs * n)) : std::string("null"));
        o << "}";
    }
    o << "\n  },\n  \"leaves\": {";
    for (uint32_t j = 0; j < g_probeLeaves; j++)
    {
        const ProbeLeaf& s = g_probeLeafSum[j];
        uint64_t up = s.upShort + s.upLong;
        o << (j ? "," : "") << "\n    \"leaf" << j << "\": {\"up_short_gbps\": " << rate(s.upShort)
          << ", \"up_long_gbps\": " << rate(s.upLong)
          << ", \"up_short_share\": " << (up ? JsonLit((double)s.upShort / up) : std::string("null"))
          << ", \"in_short_gbps\": " << rate(s.inShort) << ", \"in_long_gbps\": " << rate(s.inLong);
        for (uint32_t k = 0; k < g_probeSpines; k++)
            o << ", \"up_spine" << k << "_gbps\": " << rate(g_probeUpSum[j][k]);
        o << "}";
    }
    o << "\n  },\n  \"servers\": {";
    bool first = true;
    for (uint32_t n = 0; n < g_nodes.size(); n++)
    {
        if (g_isSwitch[n])
            continue;
        o << (first ? "" : ",") << "\n    \"server" << n << "\": {\"marked\": " << g_probeServerSum[n].marked
          << ", \"notices\": " << g_probeServerSum[n].notices << ", \"in_gbps\": " << rate(g_probeServerSum[n].in) << "}";
        first = false;
    }
    o << "\n  }\n}\n";
}

static void
Progress(int tenth)
{
    double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - g_wallStart).count();
    std::cerr << "longcable: " << tenth * 10 << "% (" << Simulator::Now().GetMicroSeconds() / 1000.0
              << " ms simulated, " << (int)wall << " s wall)" << std::endl;
    if (tenth < 10)
        Simulator::Schedule(NanoSeconds((uint64_t)llround(g_simTimeMs * 1e5)), &Progress, tenth + 1);
}

// ---------------------------------------------------------------- setup
static void
ReadTopology()
{
    std::istringstream in = ReadTokens(g_topoFile);
    uint32_t nNodes, nSwitches, nLinks;
    if (!(in >> nNodes >> nSwitches >> nLinks))
        Fail("topology: first line must be <node_count> <switch_count> <link_count>");
    if (nNodes > 65000)
        Fail("topology: at most 65000 nodes (node id is packed into the IP address)");
    g_isSwitch.assign(nNodes, false);
    for (uint32_t i = 0; i < nSwitches; i++)
    {
        uint32_t s;
        if (!(in >> s) || s >= nNodes)
            Fail("topology: bad switch id list");
        g_isSwitch[s] = true;
    }
    for (uint32_t i = 0; i < nLinks; i++)
    {
        LinkSpec L;
        if (!(in >> L.a >> L.b >> L.gbps >> L.delayNs >> L.err))
            Fail("topology: link line " + std::to_string(i + 1) +
                 " must be <a> <b> <rate_gbps> <delay_ns> <error_rate>");
        if (L.a >= nNodes || L.b >= nNodes || L.a == L.b || L.gbps <= 0)
            Fail("topology: bad link line " + std::to_string(i + 1));
        g_links.push_back(L);
    }
    std::string extra;
    if (in >> extra)
        Fail("topology: unexpected extra text '" + extra + "' (link_count too small?)");
    std::vector<uint32_t> deg(nNodes, 0);
    for (auto& L : g_links)
        deg[L.a]++, deg[L.b]++;
    for (uint32_t i = 0; i < nNodes; i++)
        if (!g_isSwitch[i] && deg[i] != 1)
            Fail("topology: host " + std::to_string(i) + " has " + std::to_string(deg[i]) +
                 " links; hosts must have exactly one");
}

static void
ReadFlows()
{
    std::istringstream in = ReadTokens(g_flowFile);
    uint32_t n;
    if (!(in >> n))
        Fail("flows: first line must be <flow_count>");
    std::map<std::pair<uint32_t, uint32_t>, uint16_t> nextPort;
    for (uint32_t i = 0; i < n; i++)
    {
        Flow f;
        if (!(in >> f.src >> f.dst >> f.size >> f.startUs))
            Fail("flows: line " + std::to_string(i + 1) + " must be <src> <dst> <size_bytes> <start_us>");
        if (f.src >= g_nodes.size() || f.dst >= g_nodes.size() || g_isSwitch[f.src] ||
            g_isSwitch[f.dst] || f.src == f.dst || f.size == 0)
            Fail("flows: bad flow on line " + std::to_string(i + 1) + " (hosts only, src != dst, size > 0)");
        if (f.size >= (1ULL << 32))
            Fail("flows: flow sizes must stay below 4 GB (RdmaRxQueuePair::m_lastNACK is 32-bit)");
        uint16_t& p = nextPort[{f.src, f.dst}];
        if (p == 0)
            p = 10000;
        f.sport = p++;
        f.dport = 100;
        f.srcIp = NodeIp(f.src);
        f.dstIp = NodeIp(f.dst);
        g_flowKey[FlowKey(f.src, f.dst, f.sport)] = g_flows.size();
        g_flows.push_back(f);
    }
}

// ---------------------------------------------------------------- generators
static std::string
SiteLetters(const std::string& v)
{
    std::string o;
    for (char c : v)
        if (c != ' ' && c != ',')
            o += c;
    return o;
}

// Writes <out>/topology.txt for a 2-level fat tree. Node ids: servers
// 0..H-1 (server h under leaf h / hostsPerLeaf), then leaves, then spines.
static void
GenerateFatTree()
{
    uint32_t L = g_leaves, S = g_spines, HP = g_hostsPerLeaf, H = L * HP;
    std::string ls = SiteLetters(g_leafSites), ss = SiteLetters(g_spineSites);
    if (L == 0 || S == 0 || HP == 0)
        Fail("--leaves, --spines and --hostsPerLeaf must be at least 1");
    if (ls.size() != L)
        Fail("--leafSites needs one site letter per leaf (" + std::to_string(L) + "), got '" + ls + "'");
    if (ss.size() != S)
        Fail("--spineSites needs one site letter per spine (" + std::to_string(S) + "), got '" + ss + "'");
    std::vector<std::vector<double>> km(L, std::vector<double>(S));
    for (uint32_t l = 0; l < L; l++)
        for (uint32_t sp = 0; sp < S; sp++)
            km[l][sp] = ls[l] == ss[sp] ? g_sameSiteKm : g_crossSiteKm;
    std::string ov = g_cableKm;
    std::replace(ov.begin(), ov.end(), ',', ' ');
    std::istringstream ovs(ov);
    std::string item;
    while (ovs >> item)
    {
        unsigned l, sp;
        double v;
        if (sscanf(item.c_str(), "L%u-S%u=%lf", &l, &sp, &v) != 3 || l >= L || sp >= S)
            Fail("--cableKm: cannot read '" + item + "' (expected like L0-S2=1000)");
        km[l][sp] = v;
    }
    uint32_t n = H + L + S;
    g_site.assign(n, 0);
    for (uint32_t h = 0; h < H; h++)
        g_site[h] = ls[h / HP];
    for (uint32_t l = 0; l < L; l++)
        g_site[H + l] = ls[l];
    for (uint32_t sp = 0; sp < S; sp++)
        g_site[H + L + sp] = ss[sp];
    std::ostringstream o;
    o << "# 2-level fat tree: " << S << " spines, " << L << " leaves, " << HP << " servers per leaf\n"
      << "# servers 0.." << H - 1 << ", leaves " << H << ".." << H + L - 1 << ", spines " << H + L << ".."
      << n - 1 << "\n# leaf-spine cable km (leaf: spine0 spine1 ...):\n";
    for (uint32_t l = 0; l < L; l++)
    {
        o << "#   L" << l << " (" << ls[l] << "):";
        for (uint32_t sp = 0; sp < S; sp++)
            o << " " << km[l][sp];
        o << "\n";
    }
    o << n << " " << (L + S) << " " << (H + L * S) << "\n";
    for (uint32_t i = H; i < n; i++)
        o << i << (i + 1 < n ? " " : "\n");
    o << "# a b rate_gbps delay_ns error_rate\n";
    for (uint32_t h = 0; h < H; h++)
        o << h << " " << H + h / HP << " " << g_hostGbps << " "
          << llround(g_hostCableM / 1000.0 * g_fiberUsPerKm * 1000) << " 0\n";
    for (uint32_t l = 0; l < L; l++)
        for (uint32_t sp = 0; sp < S; sp++)
            o << H + l << " " << H + L + sp << " " << g_fabricGbps << " "
              << llround(km[l][sp] * g_fiberUsPerKm * 1000) << " 0\n";
    g_topoFile = g_outDir + "/topology.txt";
    std::ofstream(g_topoFile) << o.str();
}

// The fan-in flows (2026-12-30, the operator's list P2, ~/project plans/autopilot.md): the 12 servers outside leaf 0 each send one
// flow to a server under leaf 0, three per receiver (with the default sites AABB one from leaf 0's own site and two from the other):
// server 0 receives from 5, 8, 12; 1 from 4, 9, 15; 2 from 7, 10, 14; 3 from 6, 11, 13. No pair is one of the seed-1 permutation's.
// A fixed list: defined for the built-in fat tree of 4 leaves with 4 servers each only.
static const uint32_t FAN_IN[12][2] = {{5, 0}, {8, 0}, {12, 0}, {4, 1}, {9, 1}, {15, 1}, {7, 2}, {10, 2}, {14, 2}, {6, 3}, {11, 3}, {13, 3}};

// multi_flow (the operator, 2026-12-30 ~23:00, and the answers of 23:08): every server sends --flowsInSite long flows to servers in its
// own site and --flowsCrossSite to servers in the other site, never under its own leaf, and receives as many. In-site flows, one draw
// for each seed trafficSeed, trafficSeed+1, ...: "leaf to leaf", the generator's own random source (std::mt19937_64 of the seed,
// std::shuffle, then the starts from the same source): leaf by leaf in order, the servers of the other leaf of its site are shuffled
// and the leaf's servers, in order, send one each to them (a same_site permutation drawn so that it always succeeds). Cross-site flows,
// one draw for each seed trafficSeed, trafficSeed+1, ...: the generator's own permutation as --trafficScope cross_site with that seed
// draws it. Then the cross-site flows are re-aimed to --crossSiteReceivers servers a site (8: all of them; 4, 2, 1: the lowest servers
// of the site's first leaf, leaf 0 and leaf 2): a flow to the k-th server of its site goes to chosen server k mod n ("same position").
// The list: the in-site draws, then the cross-site draws. Defined for the built-in fat tree of 4 leaves with 4 servers each, leaves 0
// and 1 in one site and 2 and 3 in the other.
static void
GenerateMultiFlow(const std::vector<uint32_t>& hosts)
{
    if (g_site.empty() || g_leaves != 4 || g_hostsPerLeaf != 4 || hosts.size() != 16)
        Fail("--traffic multi_flow is defined for the built-in fat tree with 4 leaves of 4 servers only");
    if (g_trafficScope != "any")
        Fail("--traffic multi_flow takes --trafficScope any only (it draws its own in-site and cross-site flows)");
    if (!g_avoidSameLeaf)
        Fail("--traffic multi_flow takes --avoidSameLeaf yes only (no flow stays under its own leaf)");
    if (g_crossSiteReceivers != 8 && g_crossSiteReceivers != 4 && g_crossSiteReceivers != 2 && g_crossSiteReceivers != 1)
        Fail("--crossSiteReceivers must be 8, 4, 2 or 1");
    if (g_flowsInSite + g_flowsCrossSite == 0)
        Fail("--traffic multi_flow needs --flowsInSite or --flowsCrossSite above 0");
    std::vector<std::vector<uint32_t>> leafHosts;   // the servers of each leaf, leaves and servers in order
    for (uint32_t h : hosts)
    {
        if (leafHosts.empty() || g_hostLeaf[leafHosts.back()[0]] != g_hostLeaf[h])
            leafHosts.push_back({});
        leafHosts.back().push_back(h);
    }
    if (leafHosts.size() != 4 || g_site[leafHosts[0][0]] != g_site[leafHosts[1][0]] || g_site[leafHosts[2][0]] != g_site[leafHosts[3][0]] ||
        g_site[leafHosts[0][0]] == g_site[leafHosts[2][0]])
        Fail("--traffic multi_flow needs leaves 0 and 1 in one site and leaves 2 and 3 in the other");
    uint64_t size = (uint64_t)llround(g_flowSizeMb * 1e6);
    std::uniform_real_distribution<double> start(0, g_startSpreadUs);
    std::ostringstream lines;
    uint32_t n = 0;
    auto put = [&](const std::pair<uint32_t, uint32_t>& pr, std::mt19937_64& r) {
        lines << pr.first << " " << pr.second << " " << size << " " << (g_startSpreadUs > 0 ? start(r) : 0.0) << "\n";
        n++;
    };
    for (uint32_t i = 0; i < g_flowsInSite; i++)
    {
        std::mt19937_64 r(g_trafficSeed + i);
        std::vector<std::pair<uint32_t, uint32_t>> pairs;
        for (size_t l = 0; l < leafHosts.size(); l++)
        {
            size_t other = (l ^ 1);   // the other leaf of its site (checked above: 0 with 1, 2 with 3)
            std::vector<uint32_t> d = leafHosts[other];
            std::shuffle(d.begin(), d.end(), r);
            for (size_t j = 0; j < leafHosts[l].size(); j++)
                pairs.push_back({leafHosts[l][j], d[j]});
        }
        for (auto& pr : pairs)
            put(pr, r);
    }
    auto across = [&](uint32_t a, uint32_t b) { return a != b && g_hostLeaf[a] != g_hostLeaf[b] && g_site[a] != g_site[b]; };
    for (uint32_t i = 0; i < g_flowsCrossSite; i++)
    {
        std::mt19937_64 r(g_trafficSeed + i);
        std::vector<uint32_t> d = hosts;
        std::vector<std::pair<uint32_t, uint32_t>> pairs;
        for (int tries = 0; tries < 200000 && pairs.empty(); tries++)
        {
            std::shuffle(d.begin(), d.end(), r);
            bool ok = true;
            for (size_t k = 0; k < hosts.size() && ok; k++)
                ok = across(hosts[k], d[k]);
            if (ok)
                for (size_t k = 0; k < hosts.size(); k++)
                    pairs.push_back({hosts[k], d[k]});
        }
        if (pairs.empty())
            Fail("traffic multi_flow: no cross-site permutation found for seed " + std::to_string(g_trafficSeed + i));
        std::vector<std::pair<uint32_t, uint32_t>> aimed;
        for (auto& pr : pairs)
        {
            std::vector<uint32_t> site, chosen;   // the receiver's site's servers in order; the chosen ones
            for (uint32_t h : hosts)
                if (g_site[h] == g_site[pr.second])
                    site.push_back(h);
            if (g_crossSiteReceivers == 8)
                chosen = site;
            else
                for (auto& lh : leafHosts)
                    if (g_site[lh[0]] == g_site[pr.second])
                    {
                        chosen.assign(lh.begin(), lh.begin() + g_crossSiteReceivers);
                        break;
                    }
            size_t k = std::find(site.begin(), site.end(), pr.second) - site.begin();
            aimed.push_back({pr.first, chosen[k % chosen.size()]});
        }
        for (auto& pr : aimed)
            put(pr, r);
    }
    std::ostringstream o;
    o << "# multi_flow (in its site " << g_flowsInSite << ", to the other site " << g_flowsCrossSite << ", cross-site receivers "
      << g_crossSiteReceivers << " a site, not within a leaf), seed " << g_trafficSeed << "\n"
      << n << "\n# src dst size_bytes start_us\n"
      << lines.str();
    g_flowFile = g_outDir + "/flows.txt";
    std::ofstream(g_flowFile) << o.str();
}

// Writes <out>/flows.txt: a random permutation (every server sends one flow
// to a different server) or all-to-all, limited by --trafficScope and
// --avoidSameLeaf; or the fan-in flows above (fan_in), or the permutation and
// after it the fan-in flows (permutation_fan_in; a pair the permutation has
// already then appears twice, as two flows). The fan-in flows' starts are
// drawn from a fresh stream of the seed, as all_to_all draws its first starts,
// so they are the same with the permutation beside them and without it.
// Needs the topology read already (hosts and their leaves).
static void
GenerateTraffic()
{
    std::vector<uint32_t> hosts;
    for (uint32_t i = 0; i < g_isSwitch.size(); i++)
        if (!g_isSwitch[i])
            hosts.push_back(i);
    if (g_traffic == "multi_flow")
        return GenerateMultiFlow(hosts);
    bool sitesKnown = !g_site.empty();
    if (g_trafficScope != "any" && !sitesKnown)
        Fail("--trafficScope needs sites, i.e. the built-in fat tree (no --topology)");
    if (g_trafficScope != "any" && g_trafficScope != "same_site" && g_trafficScope != "cross_site")
        Fail("--trafficScope must be any, same_site or cross_site");
    auto allowed = [&](uint32_t a, uint32_t b) {
        if (a == b)
            return false;
        if (g_avoidSameLeaf && g_hostLeaf[a] == g_hostLeaf[b])
            return false;
        if (g_trafficScope == "same_site" && g_site[a] != g_site[b])
            return false;
        if (g_trafficScope == "cross_site" && g_site[a] == g_site[b])
            return false;
        return true;
    };
    std::vector<std::pair<uint32_t, uint32_t>> fan;   // the fan-in flows (fan_in, permutation_fan_in)
    if (g_traffic == "fan_in" || g_traffic == "permutation_fan_in")
    {
        if (!sitesKnown || g_leaves != 4 || g_hostsPerLeaf != 4 || hosts.size() != 16)
            Fail("--traffic " + g_traffic + " is defined for the built-in fat tree with 4 leaves of 4 servers only");
        if (g_trafficScope != "any")
            Fail("--traffic " + g_traffic + " takes --trafficScope any only (its fan-in flows are a fixed list)");
        for (auto& f : FAN_IN)
            fan.push_back({f[0], f[1]});
        for (auto& f : fan)
            if (g_hostLeaf[f.first] == g_hostLeaf[f.second] || g_hostLeaf[f.second] != g_hostLeaf[fan[0].second])
                Fail("--traffic " + g_traffic + ": the fan-in list does not fit this network's leaves");
    }
    uint64_t size = (uint64_t)llround(g_flowSizeMb * 1e6);
    std::mt19937_64 rng(g_trafficSeed);
    std::vector<std::pair<uint32_t, uint32_t>> pairs;
    if (g_traffic == "all_to_all")
    {
        for (uint32_t a : hosts)
            for (uint32_t b : hosts)
                if (allowed(a, b))
                    pairs.push_back({a, b});
    }
    else if (g_traffic == "permutation" || g_traffic == "permutation_fan_in")
    {
        std::vector<uint32_t> d = hosts;
        for (int tries = 0; tries < 200000 && pairs.empty(); tries++)
        {
            std::shuffle(d.begin(), d.end(), rng);
            bool ok = true;
            for (size_t i = 0; i < hosts.size() && ok; i++)
                ok = allowed(hosts[i], d[i]);
            if (ok)
                for (size_t i = 0; i < hosts.size(); i++)
                    pairs.push_back({hosts[i], d[i]});
        }
    }
    else if (g_traffic != "fan_in")
        Fail("--traffic must be permutation, all_to_all, fan_in, permutation_fan_in or multi_flow");
    if (pairs.empty() && g_traffic != "fan_in")
        Fail("traffic: no flows satisfy --trafficScope / --avoidSameLeaf on this network");
    // permutation_fan_in: a pair the permutation already has stays twice, as two flows (the operator, 2026-12-30)
    std::uniform_real_distribution<double> start(0, g_startSpreadUs);
    std::ostringstream o;
    o << "# " << g_traffic << " (" << g_trafficScope << (g_avoidSameLeaf ? ", not within a leaf" : "")
      << "), seed " << g_trafficSeed << "\n"
      << pairs.size() + fan.size() << "\n# src dst size_bytes start_us\n";
    for (auto& pr : pairs)
        o << pr.first << " " << pr.second << " " << size << " " << (g_startSpreadUs > 0 ? start(rng) : 0.0)
          << "\n";
    if (!fan.empty())
    {
        std::mt19937_64 fanRng(g_trafficSeed);   // the fan-in flows' starts: a fresh stream of the seed (see above)
        for (auto& pr : fan)
            o << pr.first << " " << pr.second << " " << size << " " << (g_startSpreadUs > 0 ? start(fanRng) : 0.0)
              << "\n";
    }
    g_flowFile = g_outDir + "/flows.txt";
    std::ofstream(g_flowFile) << o.str();
}

// Shortest-hop routes to every host (all equal-cost next hops kept), installed
// into switches and host NICs; also min/max path delay per (node, host).
static void
BuildRoutes()
{
    uint32_t n = g_nodes.size();
    g_hostIndex.assign(n, UINT32_MAX);
    std::vector<uint32_t> hosts;
    for (uint32_t i = 0; i < n; i++)
        if (!g_isSwitch[i])
        {
            g_hostIndex[i] = hosts.size();
            hosts.push_back(i);
        }
    g_minD.assign(hosts.size(), {});
    g_maxD.assign(hosts.size(), {});
    g_nPaths.assign(hosts.size(), {});
    g_dist.assign(hosts.size(), {});
    g_minLong.assign(hosts.size(), {});
    uint64_t longNs = (uint64_t)llround(g_longCableUs * 1000);
    for (uint32_t h = 0; h < hosts.size(); h++)
    {
        uint32_t t = hosts[h];
        std::vector<uint32_t> dist(n, UINT32_MAX), order;
        std::deque<uint32_t> q{t};
        dist[t] = 0;
        while (!q.empty())
        {
            uint32_t u = q.front();
            q.pop_front();
            order.push_back(u);
            // never route THROUGH a host: only the destination itself expands
            if (!g_isSwitch[u] && u != t)
                continue;
            for (auto& e : g_adj[u])
                if (dist[e.to] == UINT32_MAX)
                {
                    dist[e.to] = dist[u] + 1;
                    q.push_back(e.to);
                }
        }
        std::vector<uint64_t> mn(n, 0), mx(n, 0), np(n, 0);
        std::vector<uint32_t> ml(n, 0);
        np[t] = 1;
        Ipv4Address dstAddr(NodeIp(t));
        for (uint32_t u : order)
        {
            if (u == t)
                continue;
            bool first = true;
            for (auto& e : g_adj[u])
            {
                if (dist[e.to] + 1 != dist[u] || (!g_isSwitch[e.to] && e.to != t))
                    continue;
                uint64_t lo = e.delayNs + mn[e.to], hi = e.delayNs + mx[e.to];
                mn[u] = first ? lo : std::min(mn[u], lo);
                uint32_t lc = (e.delayNs > longNs ? 1 : 0) + ml[e.to];
                ml[u] = first ? lc : std::min(ml[u], lc);
                mx[u] = first ? hi : std::max(mx[u], hi);
                np[u] += np[e.to];
                first = false;
                if (g_isSwitch[u])
                    DynamicCast<SwitchNode>(g_nodes[u])->AddTableEntry(dstAddr, e.ifIdx);
                else
                    g_nodes[u]->GetObject<RdmaDriver>()->m_rdma->AddTableEntry(dstAddr, e.ifIdx, false);
            }
            // adaptive_short: of the same next hops, those whose path to t (this cable + the next
            // node's shortest path) is at most --shortSlackUs longer than this switch's shortest path
            if (g_isSwitch[u] && (g_routing == "adaptive_short" ||
                                  (g_routing == "adaptive" && g_feedbackRouting == "short")))
            {
                uint64_t slackNs = (uint64_t)llround(g_shortSlackUs * 1000);
                for (auto& e : g_adj[u])
                {
                    if (dist[e.to] + 1 != dist[u] || (!g_isSwitch[e.to] && e.to != t))
                        continue;
                    g_shortAll++;
                    if (e.delayNs + mn[e.to] <= mn[u] + slackNs)
                    {
                        DynamicCast<SwitchNode>(g_nodes[u])->AddShortTableEntry(dstAddr, e.ifIdx);
                        g_shortKept++;
                    }
                }
            }
        }
        g_minD[h] = mn;
        g_maxD[h] = mx;
        g_nPaths[h] = np;
        g_dist[h] = dist;
        g_minLong[h] = ml;
        for (uint32_t s : hosts)
            if (s != t && dist[s] == UINT32_MAX)
                Fail("topology: host " + std::to_string(s) + " cannot reach host " + std::to_string(t));
    }
}

static uint64_t
DivCeil(uint64_t a, uint64_t b)
{
    return (a + b - 1) / b;
}

// ---------------------------------------------------------------- summary.json
static void
WriteSummaryJson(double wall)
{
    double winS = (g_simTimeMs - g_measureFromMs) / 1000.0;
    double eff = g_maxDataPkt > g_mtu ? (double)g_mtu / g_maxDataPkt : 1.0; // payload share of a packet
    size_t nf = g_flows.size();
    std::vector<double> gp(nf, 0), ideal(nf, 0);
    for (size_t i = 0; i < nf; i++)
    {
        uint64_t end = g_flows[i].rx ? g_flows[i].rx->ReceiverNextExpectedSeq : 0;
        uint64_t beg = i < g_deliveredAtWindow.size() ? g_deliveredAtWindow[i] : 0;
        gp[i] = (end - beg) * 8.0 / winS / 1e9;
    }
    // ideal: max-min fair share of the server links (fabric assumed non-blocking)
    std::map<uint32_t, double> hostGbps;
    for (auto& di : g_devs)
        if (!g_isSwitch[di.node])
            hostGbps[di.node] = di.bps / 1e9;
    std::map<std::pair<int, uint32_t>, double> left; // (0 = out of / 1 = into, host) -> Gb/s left
    std::set<size_t> act;
    for (size_t i = 0; i < nf; i++)
        if (g_flows[i].startUs <= g_measureFromMs * 1000)
        {
            act.insert(i);
            left[{0, g_flows[i].src}] = hostGbps[g_flows[i].src];
            left[{1, g_flows[i].dst}] = hostGbps[g_flows[i].dst];
        }
    while (!act.empty())
    {
        double best = 1e300;
        std::pair<int, uint32_t> bres;
        for (auto& [res, cap] : left)
        {
            int users = 0;
            for (size_t i : act)
                users += (res.first == 0 ? g_flows[i].src : g_flows[i].dst) == res.second;
            if (users && cap / users < best)
            {
                best = cap / users;
                bres = res;
            }
        }
        std::vector<size_t> done;
        for (size_t i : act)
            if ((bres.first == 0 ? g_flows[i].src : g_flows[i].dst) == bres.second)
                done.push_back(i);
        for (size_t i : done)
        {
            ideal[i] = best * eff;
            left[{0, g_flows[i].src}] -= best;
            left[{1, g_flows[i].dst}] -= best;
            act.erase(i);
        }
        left[bres] = 0;
    }
    // flow classes: by site letters when the fat tree is built-in, else by
    // whether some shortest path avoids every long cable
    auto cls = [&](size_t i) -> std::string {
        const Flow& f = g_flows[i];
        if (!g_site.empty())
            return g_site[f.src] == g_site[f.dst] ? "local" : "cross_site";
        return g_minLong[g_hostIndex[f.dst]][f.src] == 0 ? "local" : "cross_site";
    };
    uint64_t longNs = (uint64_t)llround(g_longCableUs * 1000);
    auto kind = [&](const DevInfo& di) -> std::string {
        if (!g_isSwitch[di.node] || !g_isSwitch[di.peer])
            return "server_cables";
        return di.delayNs > longNs ? "long_cables" : "short_cables";
    };
    struct Agg
    {
        uint32_t ports = 0;
        uint64_t pauses = 0, dropPkts = 0, dropBytes = 0;
        double pausedUs = 0, worstUs = 0, hdrmKb = 0, needKb = 0;
    };
    std::map<std::string, Agg> kinds;
    for (auto& di : g_devs)
    {
        Agg& a = kinds[kind(di)];
        a.ports++;
        a.pauses += di.pauseCount;
        a.pausedUs += di.pausedNs / 1000.0;
        a.worstUs = std::max(a.worstUs, di.pausedNs / 1000.0);
        if (g_isSwitch[di.node])
        {
            Ptr<SwitchNode> sw = DynamicCast<SwitchNode>(g_nodes[di.node]);
            a.dropPkts += sw->m_dropAdmissionPkts[di.ifIdx];
            a.dropBytes += sw->m_dropAdmissionBytes[di.ifIdx];
            a.hdrmKb = std::max(a.hdrmKb, di.hdrmGiven / 1024.0);
            a.needKb = std::max(a.needKb, di.hdrmNeeded / 1024.0);
        }
    }
    uint64_t txPkts = 0, newPkts = 0, delivered = 0, pending = 0, dropP = 0, dropB = 0;
    std::vector<size_t> ranOut;
    for (size_t i = 0; i < nf; i++)
    {
        const Flow& f = g_flows[i];
        uint64_t d = f.rx ? f.rx->ReceiverNextExpectedSeq : 0;
        txPkts += f.txPkts;
        newPkts += DivCeil(f.maxSent, g_mtu);
        delivered += d;
        pending += f.maxSent > d ? f.maxSent - d : 0;
        if (f.maxSent >= f.size && f.dataDoneUs < 0)
            ranOut.push_back(i);
    }
    for (auto& [k, a] : kinds)
        dropP += a.dropPkts, dropB += a.dropBytes;
    double totGp = 0, totIdeal = 0;
    std::map<std::string, std::array<double, 3>> byClass; // flows, goodput, ideal
    for (size_t i = 0; i < nf; i++)
    {
        totGp += gp[i];
        totIdeal += ideal[i];
        auto& c = byClass[cls(i)];
        c[0] += 1, c[1] += gp[i], c[2] += ideal[i];
    }
    auto pct = [](double a, double b) { return b > 0 ? 100 * a / b : 0.0; };
    std::ostringstream o;
    o.precision(6);
    o << "{\n  \"name\": " << JsonStr(g_name) << ",\n";
    o << "  \"settings\": {";
    for (size_t i = 0; i < g_settings.size(); i++)
        o << (i ? ", " : "") << JsonStr(g_settings[i].name) << ": " << g_settings[i].json();
    o << "},\n";
    o << "  \"topology\": " << JsonStr(g_topoFile) << ", \"flows_file\": " << JsonStr(g_flowFile) << ",\n";
    o << "  \"servers\": " << hostGbps.size() << ", \"switches\": " << g_nodes.size() - hostGbps.size()
      << ", \"links\": " << g_links.size() << ", \"flows\": " << nf << ",\n";
    o << "  \"max_rtt_us\": " << g_maxRttNs / 1000.0 << ", \"wall_seconds\": " << wall << ",\n";
    o << "  \"window_ms\": [" << g_measureFromMs << ", " << g_simTimeMs << "],\n";
    o << "  \"goodput_gbps\": " << totGp << ", \"ideal_gbps\": " << totIdeal
      << ", \"goodput_pct_of_ideal\": " << pct(totGp, totIdeal) << ",\n";
    o << "  \"by_class\": {";
    bool first = true;
    for (auto& [k, c] : byClass)
    {
        o << (first ? "" : ", ") << JsonStr(k) << ": {\"flows\": " << c[0] << ", \"goodput_gbps\": " << c[1]
          << ", \"ideal_gbps\": " << c[2] << ", \"pct_of_ideal\": " << pct(c[1], c[2]) << "}";
        first = false;
    }
    o << "},\n  \"cables\": {";
    first = true;
    for (auto& [k, a] : kinds)
    {
        o << (first ? "" : ", ") << "\n    " << JsonStr(k) << ": {\"port_ends\": " << a.ports
          << ", \"pauses\": " << a.pauses << ", \"paused_frac_avg\": " << a.pausedUs / (a.ports * g_simTimeMs * 1000)
          << ", \"paused_frac_worst_port\": " << a.worstUs / (g_simTimeMs * 1000)
          << ", \"drop_pkts\": " << a.dropPkts << ", \"drop_bytes\": " << a.dropBytes
          << ", \"headroom_kb_max\": " << a.hdrmKb << ", \"headroom_needed_kb_max\": " << a.needKb << "}";
        first = false;
    }
    o << "},\n";
    o << "  \"drops_pkts\": " << dropP << ", \"drops_bytes\": " << dropB << ",\n";
    o << "  \"data_pkts_sent\": " << txPkts << ", \"resent_pkts\": " << (txPkts > newPkts ? txPkts - newPkts : 0)
      << ", \"resent_frac\": " << (txPkts ? (double)(txPkts > newPkts ? txPkts - newPkts : 0) / txPkts : 0.0)
      << ", \"wasted_bytes\": " << (txPkts > newPkts ? txPkts - newPkts : 0) * (uint64_t)g_maxDataPkt << ",\n";
    o << "  \"delivered_bytes\": " << delivered << ", \"pending_bytes_at_end\": " << pending << ",\n";
    o << "  \"flows_out_of_data\": [";
    for (size_t k = 0; k < ranOut.size(); k++)
        o << (k ? ", " : "") << ranOut[k];
    o << "],\n  \"timeline_gbps\": [";
    size_t ns = g_totalSamples.size(), step = std::max<size_t>(1, (ns - 1) / 10);
    first = true;
    for (size_t a = 0; a + step < ns; a += step)
    {
        auto& A = g_totalSamples[a];
        auto& B = g_totalSamples[a + step];
        o << (first ? "" : ", ") << "[" << A.first / 1000 << ", " << B.first / 1000 << ", "
          << (B.second - A.second) * 8.0 / ((B.first - A.first) / 1e6) / 1e9 << "]";
        first = false;
    }
    {
        // which loss recovery ran, and what our fixes did (all hosts)
        uint64_t gapReports = 0, timeouts = 0, stale = 0, hist[8] = {0, 0, 0, 0, 0, 0, 0, 0};
        for (uint32_t n = 0; n < g_nodes.size(); n++)
            if (!g_isSwitch[n])
            {
                Ptr<RdmaHw> hw = g_nodes[n]->GetObject<RdmaDriver>()->m_rdma;
                gapReports += hw->m_cntGapReports;
                timeouts += hw->m_cntSenderTimeouts;
                stale += hw->m_cntStaleIgnored;
                for (int b = 0; b < 8; b++)
                    hist[b] += hw->m_gapAgeHist[b];
            }
        o << "],\n  \"loss_recovery\": {\"mode\": "
          << JsonStr(g_lossRecovery == "ours" ? "ours (modified by us)" : "as received (Jakob's model unchanged)")
          << ", \"gap_reports\": " << gapReports << ", \"sender_timeouts\": " << timeouts
          << ", \"stale_reports_ignored\": " << stale << ", \"gaps_closed_by_age_ms\": {";
        const char* names[8] = {"<5", "5-10", "10-12", "12-15", "15-20", "20-30", "30-60", ">=60"};
        for (int b = 0; b < 8; b++)
            o << (b ? ", " : "") << JsonStr(names[b]) << ": " << hist[b];
        o << "}},\n  \"feedback_routing\": " << JsonStr(g_feedbackRouting);
        if (g_ownNotice == "yes")
        {
            uint64_t silent = 0, sent = 0, got = 0;
            for (uint32_t n = 0; n < g_nodes.size(); n++)
                if (!g_isSwitch[n])
                {
                    Ptr<RdmaHw> hw = g_nodes[n]->GetObject<RdmaDriver>()->m_rdma;
                    silent += hw->m_cntSilentMarks;
                    sent += hw->m_cntOwnNotices;
                    got += hw->m_cntOwnNoticesIn;
                }
            o << ",\n  \"own_notice\": {\"marked_sending_nothing_back\": " << silent << ", \"notices_sent\": " << sent
              << ", \"notices_received\": " << got << "}";
        }
    }
    o << ",\n  \"per_flow\": [";
    for (size_t i = 0; i < nf; i++)
    {
        const Flow& f = g_flows[i];
        o << (i ? "," : "") << "\n    {\"flow\": " << i << ", \"src\": " << f.src << ", \"dst\": " << f.dst
          << ", \"class\": " << JsonStr(cls(i)) << ", \"paths\": " << f.nPaths
          << ", \"path_delay_us\": [" << f.minDelayNs / 1000.0 << ", " << f.maxDelayNs / 1000.0 << "]"
          << ", \"goodput_gbps\": " << gp[i] << ", \"ideal_gbps\": " << ideal[i]
          << ", \"pkts_sent\": " << f.txPkts << ", \"resent_pkts\": "
          << (f.txPkts > DivCeil(f.maxSent, g_mtu) ? f.txPkts - DivCeil(f.maxSent, g_mtu) : 0)
          << ", \"max_reorder_pkts\": " << (f.rx ? f.rx->m_maxReorderDepthPkts : 0)
          << ", \"max_gap_pkts\": " << (f.rx ? f.rx->m_maxGapPkts : 0)
          << ", \"max_gap_age_ms\": " << (f.rx ? f.rx->m_maxGapAgeNs / 1e6 : 0)
          << ", \"go_backs\": " << (f.qp ? f.qp->m_goBacks : 0)
          << ", \"ack_past_next\": " << (f.qp ? f.qp->m_ackPastNext : 0) << ", \"feedback_long_per_pkt\": ";
        if (f.fbPkts)
            o << (double)f.fbLong / f.fbPkts;
        else
            o << "null";
        o << "}";
    }
    o << "\n  ]\n}\n";
    std::ofstream(g_outDir + "/summary.json") << o.str();

    // ---- metrics.json: the measures the harness (~/project) reads, each one number over the measured window
    // (--measureFromMs to the end), except max_reorder_pkts (the whole run). Nothing per flow: the harness's AI reads it.
    // max_gap_local_pkts / max_gap_cross_pkts: the largest gap a receiving card saw (packets the arriving one was ahead
    // of the next expected byte, whatever the reorder buffer), over the flows within a site / between sites; 0 where
    // there is no such flow (one site: every flow is within it)
    {
        double slowest = 1e300;
        for (size_t i = 0; i < nf; i++)
            if (ideal[i] > 0)
                slowest = std::min(slowest, gp[i] / ideal[i]);
        auto frac = [&](const char* k) {
            auto it = byClass.find(k);
            return it != byClass.end() && it->second[2] > 0 ? it->second[1] / it->second[2] : 0.0;
        };
        uint64_t winNs = (uint64_t)llround((g_simTimeMs - g_measureFromMs) * 1e6);
        double pausedNs[3] = {0, 0, 0};
        uint32_t ends[3] = {0, 0, 0};
        for (size_t d = 0; d < g_devs.size(); d++)
        {
            int k = CableKind(g_devs[d]);
            ends[k]++;
            pausedNs[k] += g_devs[d].pausedNs - (d < g_pausedNsAtWindow.size() ? g_pausedNsAtWindow[d] : 0);
        }
        auto pausedShare = [&](int k) { return ends[k] && winNs ? pausedNs[k] / ((double)ends[k] * winNs) : 0.0; };
        uint64_t sentW = 0, resentW = 0, reorder = 0, gapLocal = 0, gapCross = 0;
        for (size_t i = 0; i < nf; i++)
        {
            const Flow& f = g_flows[i];
            uint64_t tx = f.txPkts - (i < g_txPktsAtWindow.size() ? g_txPktsAtWindow[i] : 0);
            uint64_t fresh = (f.maxSent + g_mtu - 1) / g_mtu - (i < g_newPktsAtWindow.size() ? g_newPktsAtWindow[i] : 0);
            sentW += tx;
            resentW += tx > fresh ? tx - fresh : 0;
            reorder = std::max<uint64_t>(reorder, f.rx ? f.rx->m_maxReorderDepthPkts : 0);
            uint64_t& gap = i < g_flowCross.size() && g_flowCross[i] ? gapCross : gapLocal;
            gap = std::max<uint64_t>(gap, f.rx ? f.rx->m_maxGapPkts : 0);
        }
        std::ostringstream m;
        m.precision(10);
        m << "{\"goodput_gbps\": " << totGp << ", \"ideal_gbps\": " << totIdeal
          << ", \"goodput_frac\": " << (totIdeal > 0 ? totGp / totIdeal : 0.0)
          << ", \"local_frac\": " << frac("local") << ", \"cross_site_frac\": " << frac("cross_site")
          << ", \"slowest_flow_frac\": " << (slowest < 1e300 ? slowest : 0.0)
          << ", \"drops\": " << TotalDrops() - g_dropsAtWindow
          << ", \"resent_frac\": " << (sentW ? (double)resentW / sentW : 0.0)
          << ", \"paused_long_frac\": " << pausedShare(2) << ", \"paused_short_frac\": " << pausedShare(1)
          << ", \"paused_server_frac\": " << pausedShare(0) << ", \"max_reorder_pkts\": " << reorder
          << ", \"max_gap_local_pkts\": " << gapLocal << ", \"max_gap_cross_pkts\": " << gapCross << "}\n";
        std::ofstream(g_outDir + "/metrics.json") << m.str();
    }
    std::cerr << "longcable: goodput " << totGp << " Gb/s of " << totIdeal << " possible ("
              << pct(totGp, totIdeal) << " %), drops " << dropP << ", resent "
              << (txPkts ? 100.0 * (txPkts > newPkts ? txPkts - newPkts : 0) / txPkts : 0.0) << " % -> "
              << g_outDir << "/summary.json" << std::endl;
}

// ---------------------------------------------------------------- instrument (--instrument)
// The researcher's own measuring code (2026-12-13, ~/project plans/2026-12-13-instruments-design.md): a library the harness builds from
// its text (~/project harness/instrument.h, instrument_prelude.h) and loads here, inside the harness's sandbox (harness/sandbox.py). Its
// events are trace sinks on what this program and the probe listen to anyway, and two switch hooks that only listen
// (SwitchNode::s_passHook, s_noRoomHook); each is given copied numbers, never the simulation's objects. Its record is
// instrument.csv (--instrumentOut) and instrument.json (rows, cut, error). Without --instrument none of it exists.
namespace instr_abi // the library's side is instrument_prelude.h, namespace instr: the same layout
{
struct Port
{
    int id, kind, leaf, spine, server;
};
struct Pkt
{
    int flow, bytes;
    bool data, ack, nack, notice;
};
struct Flow
{
    int id, src, dst;
    bool cross;
    double bytes;
};
struct Api
{
    int (*ports)();
    int (*flows)();
    const Port* (*port)(int);
    const Flow* (*flow)(int);
    double (*queued)(int);
    int (*paused)(int);
    double (*delivered)(int);
    double (*sent)(int);
    void (*columns)(const char*);
    void (*row)(const double*, int);
    void (*fail)(const char*);
};
} // namespace instr_abi

namespace
{
std::string g_instrPath;                    // --instrument: the library (empty: none)
double g_instrEvery = 0;                    // --instrumentEvery: seconds between two ticks (0: no tick)
std::string g_instrOut = "instrument.csv";  // --instrumentOut: the record's file in the output folder
struct InstrLib
{
    void (*start)() = nullptr;
    void (*tick)(double) = nullptr;
    void (*enqueue)(double, const instr_abi::Port*, const instr_abi::Pkt*) = nullptr;
    void (*dequeue)(double, const instr_abi::Port*, const instr_abi::Pkt*) = nullptr;
    void (*mark)(double, const instr_abi::Port*) = nullptr;
    void (*drop)(double, const instr_abi::Port*, const instr_abi::Pkt*) = nullptr;
    void (*pause)(double, const instr_abi::Port*, int) = nullptr;
    void (*send)(double, const instr_abi::Flow*, const instr_abi::Pkt*, int) = nullptr;
    void (*forward)(double, const instr_abi::Port*, const instr_abi::Port*, const instr_abi::Pkt*) = nullptr;
    void (*done)(double, const instr_abi::Flow*) = nullptr;
    void (*end)(double) = nullptr;
} g_instr;
bool g_instrOn = false;                     // loaded, and not stopped by a misuse
std::vector<instr_abi::Port> g_instrPorts;  // by g_devs index: the ports record's row
std::vector<instr_abi::Flow> g_instrFlows;
std::vector<SwitchMmu*> g_instrMmu;         // by g_devs index: the switch's buffer (null for a server's port)
std::vector<uint64_t> g_instrMaxSent;       // per flow: the highest byte its sender had put on the cable (below it: a resend)
std::vector<char> g_instrDone;
FILE* g_instrFile = nullptr;
int g_instrCols = -1;                       // -1: columns() not called yet
int g_instrItem = 0;                        // 0: a record over the time (first column t); 1: one row per port; 2: per flow
double g_instrTickT = 0;                    // when the last tick ran
double g_instrLastT = -1;
uint64_t g_instrRows = 0;
bool g_instrCut = false;
std::string g_instrError;                   // the first misuse or exception: the record stops there
std::vector<std::string> g_instrEvents;
const uint64_t INSTR_MAX_ROWS = 100000;
const int INSTR_MAX_COLS = 64;
Callback<void, uint32_t, uint32_t> g_instrPrevMark;
} // namespace

static void
InstrFail(const char* why)
{
    if (g_instrError.empty())
        g_instrError = why;
    g_instrOn = false;
}

static int
InstrPortCount()
{
    return (int)g_instrPorts.size();
}

static int
InstrFlowCount()
{
    return (int)g_instrFlows.size();
}

static const instr_abi::Port*
InstrPort(int id)
{
    static const instr_abi::Port none{-1, -1, -1, -1, -1};
    return id >= 0 && (size_t)id < g_instrPorts.size() ? &g_instrPorts[id] : &none;
}

static const instr_abi::Flow*
InstrFlow(int id)
{
    static const instr_abi::Flow none{-1, -1, -1, false, 0};
    return id >= 0 && (size_t)id < g_instrFlows.size() ? &g_instrFlows[id] : &none;
}

static double
InstrQueued(int d)
{
    if (d < 0 || (size_t)d >= g_instrMmu.size() || !g_instrMmu[d])
        return 0;
    uint64_t q = 0;
    for (uint32_t c = 1; c < SwitchMmu::qCnt; c++)
        q += g_instrMmu[d]->egress_bytes[g_devs[d].ifIdx][c];
    return (double)q;
}

static int
InstrPaused(int d)
{
    return d >= 0 && (size_t)d < g_devs.size() && g_devs[d].pausedSince >= 0 ? 1 : 0;
}

static double
InstrDelivered(int f)
{
    return f >= 0 && (size_t)f < g_flows.size() && g_flows[f].rx ? (double)g_flows[f].rx->ReceiverNextExpectedSeq : 0.0;
}

static double
InstrSent(int f)
{
    return f >= 0 && (size_t)f < g_flows.size() ? (double)g_flows[f].txWireBytes : 0.0;
}

static void
InstrColumns(const char* names)
{
    if (!g_instrOn)
        return;
    if (g_instrCols >= 0)
        return InstrFail("columns() was called twice");
    std::string s(names ? names : ""), cur;
    std::vector<std::string> cols;
    for (size_t i = 0; i <= s.size(); i++)
        if (i == s.size() || s[i] == ',')
        {
            cols.push_back(cur);
            cur.clear();
        }
        else if (s[i] != ' ')
            cur += s[i];
    std::set<std::string> seen;
    for (const auto& c : cols)
    {
        bool ok = !c.empty() && c.size() <= 40 && c[0] >= 'a' && c[0] <= 'z' && seen.insert(c).second;
        for (char ch : c)
            ok = ok && ((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '_');
        if (!ok)
            return InstrFail("columns(): each name is lower-case letters, digits and _ (starting with a letter, at most 40), each once");
    }
    if (cols.size() < 2 || cols.size() > (size_t)INSTR_MAX_COLS)
        return InstrFail("columns(): from 2 to 64 names");
    if (cols[0] != "t" && cols[0] != "port" && cols[0] != "flow")
        return InstrFail("columns(): the first is t (a record over the time), port or flow (one row each)");
    g_instrItem = cols[0] == "t" ? 0 : cols[0] == "port" ? 1 : 2;
    g_instrCols = (int)cols.size();
    for (size_t i = 0; i < cols.size(); i++)
        fprintf(g_instrFile, "%s%s", i ? "," : "", cols[i].c_str());
    fprintf(g_instrFile, "\n");
}

static void
InstrRow(const double* v, int n)
{
    if (!g_instrOn)
        return;
    if (g_instrCols < 0)
        return InstrFail("row() before columns()");
    if (n != g_instrCols)
        return InstrFail("row(): as many values as columns");
    if (g_instrRows >= INSTR_MAX_ROWS)
    {
        g_instrCut = true;
        return;
    }
    if (g_instrItem == 0)
    {
        if (!(v[0] >= g_instrLastT))
            return InstrFail("row(): in a record over the time, t never goes back");
        g_instrLastT = v[0];
    }
    else
    {
        double n = g_instrItem == 1 ? (double)g_instrPorts.size() : (double)g_instrFlows.size();
        if (!(v[0] >= 0 && v[0] < n && v[0] == std::floor(v[0])))
            return InstrFail(g_instrItem == 1 ? "row(): the first value is a port's id (0 to ports() - 1)"
                                              : "row(): the first value is a flow's id (0 to flows() - 1)");
    }
    for (int i = 0; i < n; i++)
    {
        if (std::isfinite(v[i]))
            fprintf(g_instrFile, "%s%.10g", i ? "," : "", v[i]);
        else
            fprintf(g_instrFile, "%s", i ? "," : "");
    }
    fprintf(g_instrFile, "\n");
    g_instrRows++;
}

static double
InstrNow()
{
    return Simulator::Now().GetSeconds();
}

static instr_abi::Pkt
InstrPktOf(const CustomHeader& ch, uint32_t bytes)
{
    instr_abi::Pkt k{-1, (int)bytes, ch.l3Prot == 0x11, ch.l3Prot == 0xFC, ch.l3Prot == 0xFD, ch.l3Prot == 0xFF};
    if (k.data)
    {
        auto it = g_flowKey.find(FlowKey((ch.sip >> 8) & 0xffff, (ch.dip >> 8) & 0xffff, ch.udp.sport));
        if (it != g_flowKey.end())
            k.flow = (int)it->second;
    }
    else if (k.ack || k.nack || k.notice)
    { // feedback goes from the data's receiver (sip) back to its sender (dip)
        auto it = g_fbFlow.find(((uint64_t)ch.dip << 32) | ch.sip);
        if (it != g_fbFlow.end())
            k.flow = (int)it->second;
    }
    return k;
}

static instr_abi::Pkt
InstrPktOf(Ptr<const Packet> p)
{
    CustomHeader ch(CustomHeader::L2_Header | CustomHeader::L3_Header | CustomHeader::L4_Header);
    p->PeekHeader(ch);
    return InstrPktOf(ch, p->GetSize());
}

static int
InstrDevOf(uint32_t node, uint32_t ifIdx)
{
    auto it = g_devIndex.find({node, ifIdx});
    return it == g_devIndex.end() ? -1 : (int)it->second;
}

static void
InstrOnEnqueue(uint32_t d, Ptr<const Packet> p, uint32_t qIndex)
{
    if (!g_instrOn || qIndex == 0)
        return;
    instr_abi::Pkt k = InstrPktOf(p);
    g_instr.enqueue(InstrNow(), &g_instrPorts[d], &k);
}

static void
InstrOnDequeue(uint32_t d, Ptr<const Packet> p, uint32_t qIndex)
{
    if (!g_instrOn || qIndex == 0)
        return;
    instr_abi::Pkt k = InstrPktOf(p);
    g_instr.dequeue(InstrNow(), &g_instrPorts[d], &k);
}

static void
InstrOnMark(uint32_t node, uint32_t ifIdx)
{
    if (!g_instrPrevMark.IsNull())
        g_instrPrevMark(node, ifIdx);
    int d = InstrDevOf(node, ifIdx);
    if (g_instrOn && g_instr.mark && d >= 0)
        g_instr.mark(InstrNow(), &g_instrPorts[d]);
}

static void
InstrOnNoRoom(uint32_t node, uint32_t inIf, uint32_t outIf, const CustomHeader& ch, uint32_t bytes)
{
    int d = InstrDevOf(node, inIf);
    if (!g_instrOn || d < 0)
        return;
    instr_abi::Pkt k = InstrPktOf(ch, bytes);
    g_instr.drop(InstrNow(), &g_instrPorts[d], &k);
}

static void
InstrOnPass(uint32_t node, uint32_t inIf, uint32_t outIf, const CustomHeader& ch, uint32_t bytes)
{
    int a = InstrDevOf(node, inIf), b = InstrDevOf(node, outIf);
    if (!g_instrOn || a < 0 || b < 0)
        return;
    instr_abi::Pkt k = InstrPktOf(ch, bytes);
    g_instr.forward(InstrNow(), &g_instrPorts[a], &g_instrPorts[b], &k);
}

static void
InstrOnPfc(uint32_t d, uint32_t type)
{
    if (g_instrOn)
        g_instr.pause(InstrNow(), &g_instrPorts[d], type == 1 ? 1 : 0);
}

static void
InstrOnSend(Ptr<const Packet> p, Ptr<RdmaQueuePair> qp)
{
    if (!g_instrOn)
        return;
    auto it = g_qpToFlow.find(PeekPointer(qp)); // OnQpDequeue, connected before, has registered it
    if (it == g_qpToFlow.end())
        return;
    uint32_t f = it->second;
    bool resend = qp->snd_nxt <= g_instrMaxSent[f];
    g_instrMaxSent[f] = std::max(g_instrMaxSent[f], qp->snd_nxt);
    instr_abi::Pkt k{(int)f, (int)p->GetSize(), true, false, false, false};
    g_instr.send(InstrNow(), &g_instrFlows[f], &k, resend ? 1 : 0);
}

// called by OnRxDataComplete: the receiver has all of flow f's data
static void
InstrOnDone(uint32_t f)
{
    if (!g_instrOn || !g_instr.done || f >= g_instrDone.size() || g_instrDone[f])
        return;
    g_instrDone[f] = 1;
    g_instr.done(InstrNow(), &g_instrFlows[f]);
}

static void
InstrTick()
{
    if (!g_instrOn)
        return;
    g_instrTickT = InstrNow();
    g_instr.tick(g_instrTickT);
    Time step = NanoSeconds((uint64_t)llround(g_instrEvery * 1e9));
    if (Simulator::Now() + step <= SimEnd())
        Simulator::Schedule(step, &InstrTick);
}

// after the network, the flows, the routes and the probe are set up, before the simulation runs
static void
InstrumentStart()
{
    void* h = dlopen(g_instrPath.c_str(), RTLD_NOW | RTLD_LOCAL);
    if (!h)
        Fail(std::string("--instrument: ") + dlerror());
    auto init = (void (*)(const instr_abi::Api*))dlsym(h, "instr_init");
    if (!init)
        Fail("--instrument: the library has no instr_init");
    static const instr_abi::Api api{&InstrPortCount, &InstrFlowCount, &InstrPort, &InstrFlow, &InstrQueued, &InstrPaused,
                                    &InstrDelivered, &InstrSent, &InstrColumns, &InstrRow, &InstrFail};
    auto sym = [&](const char* name, auto& fn) {
        fn = (std::remove_reference_t<decltype(fn)>)dlsym(h, (std::string("instr_") + name).c_str());
        if (fn)
            g_instrEvents.push_back(name);
    };
    sym("start", g_instr.start);
    sym("tick", g_instr.tick);
    sym("enqueue", g_instr.enqueue);
    sym("dequeue", g_instr.dequeue);
    sym("mark", g_instr.mark);
    sym("drop", g_instr.drop);
    sym("pause", g_instr.pause);
    sym("send", g_instr.send);
    sym("forward", g_instr.forward);
    sym("done", g_instr.done);
    sym("end", g_instr.end);
    if (g_instr.tick && !(g_instrEvery >= 1e-5 && g_instrEvery <= g_simTimeMs / 1000.0))
        Fail("--instrumentEvery: a step in seconds of at least 1e-5 and at most the simulated time, for tick");
    g_instrFile = fopen((g_outDir + "/" + g_instrOut).c_str(), "w");
    if (!g_instrFile)
        Fail("--instrumentOut: cannot write " + g_outDir + "/" + g_instrOut);
    // the ports: the ports record's rows (g_devs order); leaves and spines numbered by node id, as the probe does
    std::vector<char> isLeaf(g_nodes.size(), 0);
    for (auto& di : g_devs)
        if (!g_isSwitch[di.node] && g_isSwitch[di.peer])
            isLeaf[di.peer] = 1;
    std::vector<int> leafIdx(g_nodes.size(), -1), spineIdx(g_nodes.size(), -1);
    int nl = 0, ns = 0;
    for (uint32_t n = 0; n < g_nodes.size(); n++)
        if (isLeaf[n])
            leafIdx[n] = nl++;
        else if (g_isSwitch[n])
            spineIdx[n] = ns++;
    g_instrPorts.assign(g_devs.size(), instr_abi::Port{-1, -1, -1, -1, -1});
    g_instrMmu.assign(g_devs.size(), nullptr);
    for (uint32_t d = 0; d < g_devs.size(); d++)
    {
        const DevInfo& di = g_devs[d];
        instr_abi::Port& p = g_instrPorts[d];
        p.id = (int)d;
        int ck = CableKind(di);
        uint32_t a = di.node, b = di.peer;
        if (!g_isSwitch[a])
            p.server = (int)a, p.leaf = leafIdx[b];
        else if (isLeaf[a])
        {
            p.leaf = leafIdx[a];
            if (!g_isSwitch[b])
                p.kind = 0, p.server = (int)b;
            else
                p.kind = ck == 2 ? 2 : 1, p.spine = spineIdx[b];
        }
        else
        {
            p.spine = spineIdx[a];
            p.leaf = leafIdx[b];
            if (isLeaf[b])
                p.kind = ck == 2 ? 4 : 3;
        }
        if (g_isSwitch[a])
            g_instrMmu[d] = PeekPointer(DynamicCast<SwitchNode>(g_nodes[a])->m_mmu);
    }
    g_instrFlows.clear();
    for (uint32_t i = 0; i < g_flows.size(); i++)
        g_instrFlows.push_back(instr_abi::Flow{(int)i, (int)g_flows[i].src, (int)g_flows[i].dst, i < g_flowCross.size() && g_flowCross[i] == 1,
                                               (double)g_flows[i].size});
    g_instrMaxSent.assign(g_flows.size(), 0);
    g_instrDone.assign(g_flows.size(), 0);
    g_instrOn = true;
    init(&api);
    // only the events the library has are listened to
    for (uint32_t d = 0; d < g_devs.size(); d++)
    {
        const DevInfo& di = g_devs[d];
        if (g_isSwitch[di.node] && g_instr.enqueue)
            di.dev->TraceConnectWithoutContext("QbbEnqueue", MakeBoundCallback(&InstrOnEnqueue, d));
        if (g_isSwitch[di.node] && g_instr.dequeue)
            di.dev->TraceConnectWithoutContext("QbbDequeue", MakeBoundCallback(&InstrOnDequeue, d));
        if (g_instr.pause)
            di.dev->TraceConnectWithoutContext("QbbPfc", MakeBoundCallback(&InstrOnPfc, d));
        if (!g_isSwitch[di.node] && g_instr.send)
            di.dev->TraceConnectWithoutContext("RdmaQpDequeue", MakeCallback(&InstrOnSend));
    }
    if (g_instr.mark)
    {
        g_instrPrevMark = SwitchNode::s_markHook;
        SwitchNode::s_markHook = MakeCallback(&InstrOnMark);
    }
    if (g_instr.drop)
        SwitchNode::s_noRoomHook = MakeCallback(&InstrOnNoRoom);
    if (g_instr.forward)
        SwitchNode::s_passHook = MakeCallback(&InstrOnPass);
    if (g_instr.start && g_instrOn)
        g_instr.start();
    if (g_instr.tick)
        Simulator::Schedule(NanoSeconds((uint64_t)llround(g_instrEvery * 1e9)), &InstrTick);
}

// after the simulation: the tick at its end (an event at the stop time itself does not run), end(), the record's summary
static void
InstrumentFinish()
{
    double endS = SimEnd().GetSeconds();
    if (g_instrOn && g_instr.tick && g_instrTickT + g_instrEvery <= endS + 1e-12) // the tick due at the end did not run
        g_instr.tick(endS);
    if (g_instrOn && g_instr.end)
        g_instr.end(endS);
    if (g_instrFile)
        fclose(g_instrFile);
    std::ofstream o(g_outDir + "/instrument.json");
    std::string err;
    for (char c : g_instrError)
        err += c == '"' || c == '\\' ? ' ' : c;
    o << "{\"rows\": " << g_instrRows << ", \"cut\": " << (g_instrCut ? "true" : "false") << ", \"columns\": " << g_instrCols
      << ", \"error\": " << (err.empty() ? "null" : "\"" + err + "\"") << ", \"events\": [";
    for (size_t i = 0; i < g_instrEvents.size(); i++)
        o << (i ? ", " : "") << "\"" << g_instrEvents[i] << "\"";
    o << "]}\n";
}

int
main(int argc, char* argv[])
{
    CommandLine cmd(__FILE__);
    Flag(cmd, "name", "run name (recorded in summary.json)", g_name);
    Flag(cmd, "topology", "hand-written topology file (default: built-in fat tree from the flags below)", g_topoFile);
    Flag(cmd, "flows", "hand-written flow file (default: built-in traffic from the flags below)", g_flowFile);
    Flag(cmd, "out", "output folder (created if missing)", g_outDir);
    Flag(cmd, "simTimeMs", "simulated time (ms)", g_simTimeMs);
    Flag(cmd, "sampleUs", "goodput sampling interval (us)", g_sampleUs);
    Flag(cmd, "measureFromMs", "summary goodput is averaged from here to the end (ms)", g_measureFromMs);
    Flag(cmd, "seriesUs", "series.csv (the harness's record): one row this often (us)", g_seriesUs);
    // not a Flag: summary.json lists the settings of the simulation, and the probe changes none of them
    cmd.AddValue("probe", "probe.csv and probe.json, a finer record that only listens: seconds between two rows (0: none)", g_probeS);
    cmd.AddValue("probePorts", "with --probe: also each switch port's own columns in probe.csv, after the others (0: no, 1: yes)", g_probePorts);
    cmd.AddValue("instrument", "the researcher's own measuring code: a library the harness built (empty: none)", g_instrPath);
    cmd.AddValue("instrumentEvery", "with --instrument: seconds between two of its ticks", g_instrEvery);
    cmd.AddValue("instrumentOut", "with --instrument: its record's file in the output folder", g_instrOut);
    Flag(cmd, "spines", "fat tree: spine switches", g_spines);
    Flag(cmd, "leaves", "fat tree: leaf switches", g_leaves);
    Flag(cmd, "hostsPerLeaf", "fat tree: servers per leaf", g_hostsPerLeaf);
    Flag(cmd, "hostGbps", "fat tree: server link speed (Gb/s)", g_hostGbps);
    Flag(cmd, "fabricGbps", "fat tree: leaf-spine link speed (Gb/s)", g_fabricGbps);
    Flag(cmd, "leafSites", "fat tree: site letter of each leaf, e.g. AABB", g_leafSites);
    Flag(cmd, "spineSites", "fat tree: site letter of each spine, e.g. AABB", g_spineSites);
    Flag(cmd, "sameSiteKm", "fat tree: leaf-spine cable within a site (km)", g_sameSiteKm);
    Flag(cmd, "crossSiteKm", "fat tree: leaf-spine cable between sites (km)", g_crossSiteKm);
    Flag(cmd, "cableKm", "fat tree: per-cable overrides, e.g. L0-S2=1000,L1-S0=1 (km)", g_cableKm);
    Flag(cmd, "hostCableM", "fat tree: server-leaf cable (m)", g_hostCableM);
    Flag(cmd, "fiberUsPerKm", "propagation delay per km of fibre (us)", g_fiberUsPerKm);
    Flag(cmd, "traffic", "built-in traffic: permutation | all_to_all | fan_in (the 12 servers outside leaf 0 into its 4; 4 leaves of 4 servers only) | permutation_fan_in (the permutation, then fan_in's flows) | multi_flow (in-site and cross-site flows: --flowsInSite, --flowsCrossSite, --crossSiteReceivers)", g_traffic);
    Flag(cmd, "trafficScope", "built-in traffic: any | same_site | cross_site", g_trafficScope);
    Flag(cmd, "avoidSameLeaf", "built-in traffic: never send to a server under the same leaf", g_avoidSameLeaf);
    Flag(cmd, "flowSizeMb", "built-in traffic: bytes per flow (MB; < 4000)", g_flowSizeMb);
    Flag(cmd, "startSpreadUs", "built-in traffic: flows start at random in [0, this] (us)", g_startSpreadUs);
    Flag(cmd, "trafficSeed", "built-in traffic: random seed", g_trafficSeed);
    // multi_flow's settings: parsed always, listed in summary.json's settings only with --traffic=multi_flow (after cmd.Parse below),
    // so that every other run's files stay byte for byte as before
    cmd.AddValue("flowsInSite", "multi_flow: long flows each server sends to servers in its own site (never under its own leaf)", g_flowsInSite);
    cmd.AddValue("flowsCrossSite", "multi_flow: long flows each server sends to servers in the other site", g_flowsCrossSite);
    cmd.AddValue("crossSiteReceivers", "multi_flow: servers a site that receive the cross-site flows: 8 (all), 4, 2 or 1 (the lowest "
                 "servers of leaf 0 and leaf 2)", g_crossSiteReceivers);
    Flag(cmd, "longCableUs", "summary: cables with a longer one-way delay count as long (us)", g_longCableUs);
    Flag(cmd, "routing", "ecmp (per-flow hash) | adaptive (per-packet, least-queued uplink) | adaptive_short (the same among "
                         "the uplinks whose path is at most --shortSlackUs longer than the shortest)", g_routing);
    Flag(cmd, "shortSlackUs", "adaptive_short: how much longer (one-way propagation delay, us) than the shortest path a "
                              "next hop's path may be", g_shortSlackUs);
    Flag(cmd, "ccMode", "0 none, 1 DCQCN, 3 HPCC, 7 TIMELY, 8 DCTCP, 10 HPCC-PINT", g_ccMode);
    Flag(cmd, "window", "auto | off | bdp (sender window = path BDP)", g_window);
    Flag(cmd, "mtu", "payload bytes per packet", g_mtu);
    Flag(cmd, "pg", "priority group (PFC class) of the data", g_pg);
    Flag(cmd, "ackHighPrio", "ACK/NACK in the never-paused queue 0", g_ackHighPrio);
    Flag(cmd, "rtxMode", "0 go-back-N, 1 selective repeat", g_rtxMode);
    Flag(cmd, "reorderPkts", "receiver reorder buffer in packets (0 = off)", g_reorderPkts);
    Flag(cmd, "rtoUs", "receiver timeout (us), selective repeat only", g_rtoUs);
    Flag(cmd, "nackIntervalUs", "min gap between NACKs for the same hole (us)", g_nackIntervalUs);
    Flag(cmd, "lossRecovery", "as_received (Jakob's model unchanged) | ours (modified by us: a sender timer, a gap "
                              "timer, stale reports ignored, whole gaps resent); with ours, rtoUs and nackIntervalUs "
                              "give way to senderTimerMs and repeatMs", g_lossRecovery);
    Flag(cmd, "senderTimerMs", "ours: the sender's resend timer (ms), also the selective-repeat silence timer",
         g_senderTimerMs);
    Flag(cmd, "lossThresholdMs", "ours: a gap older than this is reported (ms)", g_lossThresholdMs);
    Flag(cmd, "repeatMs", "ours: a report for the same gap repeats no sooner than this (ms)", g_repeatMs);
    Flag(cmd, "ownNotice", "with dcqcn: yes = a marked packet that sends nothing back (held, a duplicate, its loss report held "
                           "back) sends the sender a notice of its own, at most one per 50 us a flow; no = as received", g_ownNotice);
    Flag(cmd, "lossThresholdEcmpMs", "ours under ecmp: a gap older than this is reported (ms); 0 = lossThresholdMs", g_lossThresholdEcmpMs);
    Flag(cmd, "holdSender", "ours, selective repeat: yes = never more in flight than the receiver's reorder buffer "
                            "(above 0)", g_holdSender);
    Flag(cmd, "feedbackRouting", "adaptive routings: hash (per flow, as before) | data (like data) | short (short "
                                 "routes)", g_feedbackRouting);
    Flag(cmd, "testDropFlow", "checks only: drop one data packet of this flow at its first switch (-1 = none)",
         g_testDropFlow);
    Flag(cmd, "testDropPkt", "checks only: which packet of that flow (its index; -1 = its last)", g_testDropPkt);
    Flag(cmd, "l2Chunk", "RdmaHw L2ChunkSize", g_l2Chunk);
    Flag(cmd, "l2AckInterval", "RdmaHw L2AckInterval", g_l2AckInterval);
    Flag(cmd, "bufferMb", "switch packet buffer (MB, per switch)", g_bufferMb);
    Flag(cmd, "headroom", "per_cable | per_cable_capped | fixed", g_hdrmPolicy);
    Flag(cmd, "pfc", "on | off | off_long: pause frames on every port; on none (lossy: no headroom, the whole buffer shared, "
                     "a port over its share drops); or off on the long cables only (both ends)", g_pfc);
    Flag(cmd, "headroomCapKb", "cap for per_cable_capped (KB per port)", g_hdrmCapKb);
    Flag(cmd, "headroomFixedKb", "headroom for fixed (KB per port)", g_hdrmFixedKb);
    Flag(cmd, "pfcShift", "PFC dynamic threshold alpha = 1/2^shift (third.cc: 3)", g_pfcShift);
    Flag(cmd, "ecn", "auto | on | off (auto = on for DCQCN/DCTCP)", g_ecn);
    Flag(cmd, "kminKb", "ECN kmin at 100 Gb/s (KB; scaled by port rate)", g_kminKb);
    Flag(cmd, "kmaxKb", "ECN kmax at 100 Gb/s (KB; scaled by port rate)", g_kmaxKb);
    Flag(cmd, "pmax", "ECN max marking probability", g_pmax);
    Flag(cmd, "rateAiMbps", "DCQCN additive increase", g_rateAiMbps);
    Flag(cmd, "rateHaiMbps", "DCQCN hyper increase", g_rateHaiMbps);
    Flag(cmd, "minRateMbps", "min sending rate", g_minRateMbps);
    Flag(cmd, "rpTimerUs", "DCQCN rate increase timer (us)", g_rpTimerUs);
    Flag(cmd, "alphaResumeUs", "DCQCN alpha update interval (us)", g_alphaResumeUs);
    Flag(cmd, "ewmaGain", "DCQCN g", g_ewmaGain);
    Flag(cmd, "rateDecreaseUs", "DCQCN rate decrease check interval (us)", g_rateDecreaseUs);
    Flag(cmd, "fastRecoveryTimes", "DCQCN fast recovery stages", g_fastRecoveryTimes);
    Flag(cmd, "clampTargetRate", "DCQCN clamp target rate", g_clampTargetRate);
    Flag(cmd, "rateOnFirstCnp", "DCQCN fraction of rate on first CNP", g_rateOnFirstCnp);
    Flag(cmd, "targetUtil", "HPCC target utilisation", g_targetUtil);
    Flag(cmd, "miThresh", "HPCC MI threshold", g_miThresh);
    Flag(cmd, "fastReact", "HPCC fast react", g_fastReact);
    Flag(cmd, "multiRate", "HPCC multiple rates", g_multiRate);
    Flag(cmd, "sampleFeedback", "HPCC sample feedback", g_sampleFeedback);
    Flag(cmd, "seed", "random seed", g_seed);
    Flag(cmd, "printMmuDrops", "let SwitchMmu print a line per dropped packet", g_printMmuDrops);
    cmd.Parse(argc, argv);
    if (g_traffic == "multi_flow")   // its settings in summary.json's list, after trafficSeed
    {
        size_t at = 0;
        while (at < g_settings.size() && g_settings[at].name != "trafficSeed")
            at++;
        at = at < g_settings.size() ? at + 1 : g_settings.size();
        g_settings.insert(g_settings.begin() + at, {{"flowsInSite", []() { return JsonLit(g_flowsInSite); }},
                                                    {"flowsCrossSite", []() { return JsonLit(g_flowsCrossSite); }},
                                                    {"crossSiteReceivers", []() { return JsonLit(g_crossSiteReceivers); }}});
    }

    std::filesystem::create_directories(g_outDir);
    if (!(g_measureFromMs >= 0 && g_measureFromMs < g_simTimeMs))
        Fail("--measureFromMs must be >= 0 and below --simTimeMs");
    if (g_routing != "ecmp" && g_routing != "adaptive" && g_routing != "adaptive_short")
        Fail("--routing must be ecmp, adaptive or adaptive_short");
    if (g_lossRecovery != "as_received" && g_lossRecovery != "ours")
        Fail("--lossRecovery must be as_received or ours");
    if (g_feedbackRouting != "hash" && g_feedbackRouting != "data" && g_feedbackRouting != "short")
        Fail("--feedbackRouting must be hash, data or short");
    if (g_ownNotice != "yes" && g_ownNotice != "no")
        Fail("--ownNotice must be yes or no");
    if (!(g_lossThresholdEcmpMs >= 0))
        Fail("--lossThresholdEcmpMs must be 0 or above");
    if (g_holdSender != "yes" && g_holdSender != "no")
        Fail("--holdSender must be yes or no");
    if (!(g_senderTimerMs > 0) || !(g_lossThresholdMs > 0) || !(g_repeatMs > 0))
        Fail("--senderTimerMs, --lossThresholdMs and --repeatMs must be above 0");
    if (!(g_shortSlackUs >= 0))
        Fail("--shortSlackUs must be >= 0");
    // the measures assume every flow runs through the whole measured part (its fair share is
    // computed once, for the flows started by --measureFromMs)
    if (g_startSpreadUs > g_measureFromMs * 1000)
        Fail("--startSpreadUs (" + JsonLit(g_startSpreadUs) + " us) must not exceed --measureFromMs (" +
             JsonLit(g_measureFromMs) + " ms): every flow must have started when the measured part begins");
    if (g_hdrmPolicy != "per_cable" && g_hdrmPolicy != "per_cable_capped" && g_hdrmPolicy != "fixed")
        Fail("--headroom must be per_cable, per_cable_capped or fixed");
    if (g_pfc != "on" && g_pfc != "off" && g_pfc != "off_long")
        Fail("--pfc must be on, off or off_long");
    if (g_window != "auto" && g_window != "off" && g_window != "bdp")
        Fail("--window must be auto, off or bdp");
    if (g_l2AckInterval == 0 || g_l2Chunk == 0)
        Fail("--l2AckInterval and --l2Chunk must be > 0 (RdmaHw divides by the chunk size)");
    if (g_pg == 0 || g_pg > 7)
        Fail("--pg must be 1..7 (0 is the control queue)");
    RngSeedManager::SetSeed(g_seed);
    SwitchMmu::s_printDrops = g_printMmuDrops;

    // INT header layout depends on the congestion control (as in third.cc).
    if (g_ccMode == 3)
        IntHeader::mode = IntHeader::NORMAL;
    else if (g_ccMode == 7)
        IntHeader::mode = IntHeader::TS;
    else if (g_ccMode == 10)
        IntHeader::mode = IntHeader::PINT;
    else
        IntHeader::mode = IntHeader::NONE;
    RdmaEgressQueue::ack_q_idx = g_ackHighPrio ? 0 : g_pg;
    bool winOn = g_window == "bdp" || (g_window == "auto" && (g_ccMode == 3 || g_ccMode == 8 || g_ccMode == 10));
    bool ecnOn = g_ecn == "on" || (g_ecn == "auto" && (g_ccMode == 1 || g_ccMode == 8));

    if (g_topoFile.empty())
        GenerateFatTree();
    ReadTopology();
    g_hostLeaf.assign(g_isSwitch.size(), -1);
    for (auto& L : g_links)
    {
        if (!g_isSwitch[L.a])
            g_hostLeaf[L.a] = L.b;
        if (!g_isSwitch[L.b])
            g_hostLeaf[L.b] = L.a;
    }

    // nodes (ids = creation order)
    for (uint32_t i = 0; i < g_isSwitch.size(); i++)
    {
        if (g_isSwitch[i])
            g_nodes.push_back(CreateObject<SwitchNode>());
        else
            g_nodes.push_back(CreateObject<Node>());
        NS_ABORT_UNLESS(g_nodes.back()->GetId() == i);
    }
    InternetStackHelper internet;
    for (auto& nd : g_nodes)
        internet.Install(nd); // loopback = device 0, so qbb devices start at 1

    // links
    QbbHelper qbb;
    g_adj.assign(g_nodes.size(), {});
    for (uint32_t i = 0; i < g_links.size(); i++)
    {
        const LinkSpec& L = g_links[i];
        uint64_t bps = (uint64_t)llround(L.gbps * 1e9);
        qbb.SetDeviceAttribute("DataRate", DataRateValue(DataRate(bps)));
        qbb.SetChannelAttribute("Delay", TimeValue(NanoSeconds(L.delayNs)));
        NetDeviceContainer d = qbb.Install(g_nodes[L.a], g_nodes[L.b]);
        Ptr<QbbNetDevice> da = DynamicCast<QbbNetDevice>(d.Get(0)), db = DynamicCast<QbbNetDevice>(d.Get(1));
        if (L.err > 0)
            for (auto dev : {da, db})
            {
                Ptr<RateErrorModel> rem = CreateObject<RateErrorModel>();
                rem->SetAttribute("ErrorRate", DoubleValue(L.err));
                rem->SetAttribute("ErrorUnit", StringValue("ERROR_UNIT_PACKET"));
                dev->SetReceiveErrorModel(rem);
            }
        // addresses: hosts get their node-id IP (RdmaHw decodes node ids from
        // it); switch ports get a throw-away per-link address, which SendPfc
        // reads as the PFC frame's source.
        uint32_t ends[2] = {L.a, L.b};
        Ptr<QbbNetDevice> devs[2] = {da, db};
        for (int k = 0; k < 2; k++)
        {
            Ptr<Ipv4> ipv4 = g_nodes[ends[k]]->GetObject<Ipv4>();
            int32_t idx = ipv4->AddInterface(devs[k]);
            NS_ABORT_MSG_UNLESS((uint32_t)idx == devs[k]->GetIfIndex(), "ipv4 interface != device index");
            Ipv4Address a = g_isSwitch[ends[k]]
                                ? Ipv4Address(((10u << 24) | ((i / 254 + 1) << 16) | ((i % 254 + 1) << 8) | (k + 1)))
                                : Ipv4Address(NodeIp(ends[k]));
            ipv4->AddAddress(idx, Ipv4InterfaceAddress(a, g_isSwitch[ends[k]] ? Ipv4Mask("255.255.255.0") : Ipv4Mask(0xff000000)));
            ipv4->SetUp(idx);
        }
        g_adj[L.a].push_back({L.b, da->GetIfIndex(), L.delayNs, bps});
        g_adj[L.b].push_back({L.a, db->GetIfIndex(), L.delayNs, bps});
        for (int k = 0; k < 2; k++)
        {
            DevInfo di;
            di.node = ends[k];
            di.ifIdx = devs[k]->GetIfIndex();
            di.peer = ends[1 - k];
            di.peerIf = devs[1 - k]->GetIfIndex();
            di.link = i;
            di.dev = devs[k];
            di.bps = bps;
            di.delayNs = L.delayNs;
            uint32_t di_idx = g_devs.size();
            g_devIndex[{di.node, di.ifIdx}] = di_idx;
            g_devs.push_back(di);
            devs[k]->TraceConnectWithoutContext("PhyTxBegin", MakeBoundCallback(&OnPhyTx, di_idx));
            devs[k]->TraceConnectWithoutContext("QbbPfc", MakeBoundCallback(&OnPfc, di_idx));
            if (!g_isSwitch[ends[k]])
                devs[k]->TraceConnectWithoutContext("RdmaQpDequeue", MakeCallback(&OnQpDequeue));
        }
    }

    if (g_flowFile.empty())
        GenerateTraffic();
    ReadFlows();

    // host NICs
    uint64_t nicBps = 0;
    for (uint32_t i = 0; i < g_nodes.size(); i++)
    {
        if (g_isSwitch[i])
            continue;
        Ptr<RdmaHw> hw = CreateObject<RdmaHw>();
        hw->SetAttribute("Mtu", UintegerValue(g_mtu));
        hw->SetAttribute("CcMode", UintegerValue(g_ccMode));
        hw->SetAttribute("L2ChunkSize", UintegerValue(g_l2Chunk));
        hw->SetAttribute("L2AckInterval", UintegerValue(g_l2AckInterval));
        hw->SetAttribute("L2BackToZero", BooleanValue(false));
        hw->SetAttribute("RetransmitMode", UintegerValue(g_rtxMode));
        hw->SetAttribute("ReorderEnabled", BooleanValue(g_reorderPkts > 0));
        hw->SetAttribute("ReorderBufferPackets", UintegerValue(g_reorderPkts));
        bool ours = g_lossRecovery == "ours";
        hw->SetAttribute("RtoNs", DoubleValue(ours ? g_senderTimerMs * 1e6 : g_rtoUs * 1000.0));
        hw->SetAttribute("NACKGenerationInterval", DoubleValue(ours ? g_repeatMs * 1000.0 : g_nackIntervalUs));
        hw->SetAttribute("LossFix", BooleanValue(ours));
        hw->SetAttribute("SenderRtoNs", DoubleValue(g_senderTimerMs * 1e6));
        hw->SetAttribute("LossThresholdNs", DoubleValue((g_routing == "ecmp" && g_lossThresholdEcmpMs > 0 ? g_lossThresholdEcmpMs : g_lossThresholdMs) * 1e6));
        hw->SetAttribute("OwnNotice", BooleanValue(g_ownNotice == "yes"));
        hw->SetAttribute("HoldSender", BooleanValue(g_holdSender == "yes"));
        hw->SetAttribute("GPUsPerServer", UintegerValue(1));
        hw->SetAttribute("MinRate", DataRateValue(DataRate((uint64_t)(g_minRateMbps * 1e6))));
        hw->SetAttribute("RateAI", DataRateValue(DataRate((uint64_t)(g_rateAiMbps * 1e6))));
        hw->SetAttribute("RateHAI", DataRateValue(DataRate((uint64_t)(g_rateHaiMbps * 1e6))));
        hw->SetAttribute("RPTimer", DoubleValue(g_rpTimerUs));
        hw->SetAttribute("AlphaResumInterval", DoubleValue(g_alphaResumeUs));
        hw->SetAttribute("EwmaGain", DoubleValue(g_ewmaGain));
        hw->SetAttribute("RateDecreaseInterval", DoubleValue(g_rateDecreaseUs));
        hw->SetAttribute("FastRecoveryTimes", UintegerValue(g_fastRecoveryTimes));
        hw->SetAttribute("ClampTargetRate", BooleanValue(g_clampTargetRate));
        hw->SetAttribute("RateOnFirstCnp", DoubleValue(g_rateOnFirstCnp));
        hw->SetAttribute("TargetUtil", DoubleValue(g_targetUtil));
        hw->SetAttribute("MiThresh", UintegerValue(g_miThresh));
        hw->SetAttribute("FastReact", BooleanValue(g_fastReact));
        hw->SetAttribute("MultiRate", BooleanValue(g_multiRate));
        hw->SetAttribute("SampleFeedback", BooleanValue(g_sampleFeedback));
        hw->SetAttribute("VarWin", BooleanValue(winOn));
        Ptr<RdmaDriver> drv = CreateObject<RdmaDriver>();
        drv->SetNode(g_nodes[i]);
        drv->SetRdmaHw(hw);
        g_nodes[i]->AggregateObject(drv);
        drv->Init();
        drv->TraceConnectWithoutContext("QpComplete", MakeCallback(&OnQpComplete));
        hw->SetRxDataCompleteCallback(MakeCallback(&OnRxDataComplete));
        uint64_t r = DynamicCast<QbbNetDevice>(g_nodes[i]->GetDevice(1))->GetDataRate().GetBitRate();
        nicBps = nicBps ? std::min(nicBps, r) : r;
    }

    BuildRoutes();

    // per-pair RTT / BDP (longest equal-cost path) -> window, base RTT, MaxRtt
    uint32_t wirePkt = g_mtu + 80;  // generous header allowance for RTT/headroom maths
    for (uint32_t s = 0; s < g_nodes.size(); s++)
    {
        if (g_isSwitch[s])
            continue;
        for (uint32_t t = 0; t < g_nodes.size(); t++)
        {
            if (g_isSwitch[t] || s == t)
                continue;
            uint32_t h = g_hostIndex[t];
            uint64_t hops = g_dist[h][s];
            uint64_t rtt = 2 * g_maxD[h][s] + hops * DivCeil((uint64_t)(wirePkt + 64) * 8 * 1000000000ULL, nicBps);
            g_maxRttNs = std::max(g_maxRttNs, rtt);
        }
    }
    for (auto& f : g_flows)
    {
        uint32_t h = g_hostIndex[f.dst];
        f.minDelayNs = g_minD[h][f.src];
        f.maxDelayNs = g_maxD[h][f.src];
        f.nPaths = g_nPaths[h][f.src];
        f.hops = g_dist[h][f.src];
        f.rttNs = 2 * f.maxDelayNs + f.hops * DivCeil((uint64_t)(wirePkt + 64) * 8 * 1000000000ULL, nicBps);
        f.bdpBytes = f.rttNs * nicBps / 8 / 1000000000ULL;
        if (winOn)
        {
            if (f.bdpBytes >= (1ULL << 32))
                Fail("flows: a path's BDP exceeds 4 GB, too large for the 32-bit window");
            f.win = (uint32_t)std::max<uint64_t>(f.bdpBytes, g_mtu);
        }
    }
    for (auto& f : g_flows)   // within a site or between sites, as summary.json's classes
        g_flowCross.push_back(!g_site.empty() ? g_site[f.src] != g_site[f.dst] : g_minLong[g_hostIndex[f.dst]][f.src] != 0);
    if (g_maxRttNs >= (1ULL << 32))
        Fail("the longest RTT exceeds 4.29 s (SwitchNode MaxRtt is 32-bit)");

    // switches: routing scheme, CC, buffer split (headroom / reserve / shared)
    std::ostringstream info;
    uint64_t bufBytes = (uint64_t)llround(g_bufferMb * 1024 * 1024);
    if (bufBytes >= (1ULL << 32))
        Fail("--bufferMb must stay below 4096 MB (SwitchMmu uses 32-bit byte counts)");
    for (uint32_t i = 0; i < g_nodes.size(); i++)
    {
        if (!g_isSwitch[i])
            continue;
        Ptr<SwitchNode> sw = DynamicCast<SwitchNode>(g_nodes[i]);
        sw->SetAttribute("EcnEnabled", BooleanValue(ecnOn));
        sw->SetAttribute("CcMode", UintegerValue(g_ccMode));
        sw->SetAttribute("AckHighPrio", UintegerValue(g_ackHighPrio ? 1 : 0));
        sw->SetAttribute("MaxRtt", UintegerValue(g_maxRttNs));
        if (g_routing == "adaptive_short")
            sw->SetFatTreeAdaptiveShort();
        else
            sw->SetFatTreeAdaptive(g_routing == "adaptive");
        sw->SetFeedbackRouting(g_feedbackRouting == "data" ? 1 : g_feedbackRouting == "short" ? 2 : 0);
        uint64_t totalHdrm = 0;
        uint32_t nDev = sw->GetNDevices();
        for (uint32_t j = 1; j < nDev; j++)
        {
            Ptr<QbbNetDevice> dev = DynamicCast<QbbNetDevice>(sw->GetDevice(j));
            uint64_t rate = dev->GetDataRate().GetBitRate();
            uint64_t delay = DynamicCast<QbbChannel>(dev->GetChannel())->GetDelay().GetNanoSeconds();
            double scale = rate / 100e9;
            sw->m_mmu->ConfigEcn(j, (uint32_t)llround(g_kminKb * scale), (uint32_t)llround(g_kmaxKb * scale), g_pmax);
            // What a lossless port needs: everything that can still arrive
            // after this port decides to pause -- third.cc's 3 x (rate x
            // one-way cable delay) -- plus a few packets because pause and
            // sender both act on whole packets.
            uint64_t needed = (uint64_t)((long double)rate * delay * 3 / 8 / 1e9) + 4ULL * wirePkt;
            uint64_t given = needed;
            if (g_hdrmPolicy == "per_cable_capped")
                given = std::min<uint64_t>(needed, (uint64_t)(g_hdrmCapKb * 1024));
            else if (g_hdrmPolicy == "fixed")
                given = (uint64_t)(g_hdrmFixedKb * 1024);
            // Ours, --pfc: a port without pause frames (both ends of its cable) keeps no headroom.
            if (g_pfc == "off" || (g_pfc == "off_long" && delay > (uint64_t)llround(g_longCableUs * 1000)))
            {
                given = 0;
                Ptr<Channel> ch = dev->GetChannel();
                for (std::size_t e = 0; e < ch->GetNDevices(); e++)
                    ch->GetDevice(e)->SetAttribute("QbbEnabled", BooleanValue(false));
            }
            if (given >= (1ULL << 31))
                Fail("switch " + std::to_string(i) + " port " + std::to_string(j) + ": headroom " +
                     std::to_string(given >> 20) + " MB is too large for SwitchMmu's 32-bit counters");
            sw->m_mmu->ConfigHdrm(j, (uint32_t)given);
            totalHdrm += given;
            uint32_t shift = g_pfcShift;
            uint64_t r = rate;
            while (r > nicBps && shift > 0)
            {
                shift--;
                r /= 2;
            }
            sw->m_mmu->pfc_a_shift[j] = shift;
            DevInfo& di = g_devs[g_devIndex[{i, j}]];
            di.hdrmGiven = given;
            di.hdrmNeeded = needed;
        }
        sw->m_mmu->ConfigNPort(nDev - 1);
        uint64_t reserve = (uint64_t)sw->m_mmu->reserve * (nDev - 1);
        // SwitchMmu::GetPfcThreshold computes buffer - headroom - reserve in
        // uint32 and would silently wrap, so refuse a buffer that is too small.
        uint64_t minShared = 1024 * 1024;
        if (totalHdrm + reserve + minShared > bufBytes)
        {
            std::ostringstream m;
            m.precision(4);
            m << SwitchName(i) << ": its ports' headroom (" << totalHdrm / 1048576.0 << " MB) and reserve ("
              << reserve / 1048576.0 << " MB) leave less than 1 MB of its " << g_bufferMb
              << " MB buffer to share; bufferMb must be at least "
              << (totalHdrm + reserve + minShared + 1048575) / 1048576
              << " with these headroom settings (headroom, headroomCapKb, headroomFixedKb), or the headroom lower";
            Fail(m.str());
        }
        sw->m_mmu->ConfigBufferSize((uint32_t)bufBytes);
        sw->m_mmu->node_id = sw->GetId();
        info << SwitchName(i) << ": buffer " << g_bufferMb << " MB = headroom " << totalHdrm / 1048576.0
             << " MB + reserve " << reserve / 1048576.0 << " MB + shared "
             << (bufBytes - totalHdrm - reserve) / 1048576.0 << " MB\n";
    }

    // flows
    for (uint32_t i = 0; i < g_flows.size(); i++)
        if (g_flows[i].startUs * 1000 < g_simTimeMs * 1e6)
            Simulator::Schedule(NanoSeconds((uint64_t)llround(g_flows[i].startUs * 1000)), &StartFlow, i);

    g_goodput = fopen((g_outDir + "/goodput.csv").c_str(), "w");
    if (!g_goodput)
        Fail("cannot write into --out " + g_outDir);
    fprintf(g_goodput, "time_us");
    for (uint32_t i = 0; i < g_flows.size(); i++)
        fprintf(g_goodput, ",f%u", i);
    fprintf(g_goodput, "\n");
    Simulator::Schedule(Seconds(0), &Sample);
    g_series.open(g_outDir + "/series.csv");
    g_series << "t,goodput_gbps,local_gbps,cross_site_gbps,sent_gbps,drops,paused_long,paused_short,paused_server,max_queue_kb\n";
    if (!(g_seriesUs > 0))
        Fail("--seriesUs must be above 0");
    if (!(g_probeS == 0 || (g_probeS >= 1e-6 && g_probeS <= g_simTimeMs / 1000.0)))
        Fail("--probe is 0 (none) or a step in seconds of at least 1e-6 and at most the simulated time");
    Simulator::Schedule(Seconds(0), &SeriesSample);
    Simulator::Schedule(NanoSeconds((uint64_t)llround(g_measureFromMs * 1e6)), &SnapshotWindowStart);
    g_wallStart = std::chrono::steady_clock::now();
    Simulator::Schedule(NanoSeconds((uint64_t)llround(g_simTimeMs * 1e5)), &Progress, 1);

    std::cerr << "longcable: " << g_nodes.size() << " nodes, " << g_links.size() << " links, "
              << g_flows.size() << " flows, max RTT " << g_maxRttNs / 1000.0 << " us, running "
              << g_simTimeMs << " ms" << std::endl;
    Simulator::Stop(SimEnd());
    // per-flow records of where its feedback went (fault C)
    g_longNsCut = (uint64_t)llround(g_longCableUs * 1000);
    for (uint32_t i = 0; i < g_flows.size(); i++)
        g_fbFlow[((uint64_t)g_flows[i].srcIp << 32) | g_flows[i].dstIp] = i;
    SwitchNode::s_forwardHook = MakeCallback(&OnForward);
    if (g_probeS > 0)
        ProbeStart();
    if (!g_instrPath.empty())
        InstrumentStart();
    if (g_testDropFlow >= 0 && (uint64_t)g_testDropFlow < g_flows.size())
        SwitchNode::s_dropHook = MakeCallback(&OnTestDrop);
    Simulator::Run();
    double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - g_wallStart).count();
    fclose(g_goodput);
    // the record's last row: the step that ends when the simulation stops (an event at the stop time itself does not run), so that
    // the record covers the measured part to its end, as metrics.json does
    if (g_lastSeriesUs < SimEnd().GetNanoSeconds() / 1000.0 - 1e-3)
        SeriesSample();
    g_series.close();
    if (g_probeS > 0)
        ProbeFinish();
    if (!g_instrPath.empty())
        InstrumentFinish();

    // ---- results
    int64_t endNs = SimEnd().GetNanoSeconds();
    for (auto& di : g_devs)
        if (di.pausedSince >= 0)
        {
            di.pausedNs += endNs - di.pausedSince;
            di.pausedSince = -1;
        }
    {
        std::ofstream o(g_outDir + "/flows.csv");
        o << "flow,src,dst,size_bytes,start_us,sport,paths,hops,min_path_delay_us,max_path_delay_us,"
             "rtt_us,window_bytes,delivered_bytes,max_sent_bytes,tx_data_pkts,tx_wire_bytes,data_done_us,"
             "qp_done_us,max_reorder_pkts,max_gap_pkts\n";
        for (uint32_t i = 0; i < g_flows.size(); i++)
        {
            Flow& f = g_flows[i];
            o << i << "," << f.src << "," << f.dst << "," << f.size << "," << f.startUs << "," << f.sport
              << "," << f.nPaths << "," << f.hops << "," << f.minDelayNs / 1000.0 << ","
              << f.maxDelayNs / 1000.0 << "," << f.rttNs / 1000.0 << "," << f.win << ","
              << (f.rx ? f.rx->ReceiverNextExpectedSeq : 0) << "," << f.maxSent << "," << f.txPkts << ","
              << f.txWireBytes
              << "," << f.dataDoneUs << "," << f.qpDoneUs << ","
              << (f.rx ? f.rx->m_maxReorderDepthPkts : 0) << "," << (f.rx ? f.rx->m_maxGapPkts : 0) << "\n";
        }
    }
    {
        std::ofstream o(g_outDir + "/ports.csv");
        o << "node,is_switch,if,peer,peer_if,link,rate_gbps,cable_delay_us,tx_bytes,paused_times,"
             "paused_us,drop_pkts,drop_bytes,headroom_kb,headroom_needed_kb\n";
        for (auto& di : g_devs)
        {
            uint64_t dp = 0, db = 0;
            if (g_isSwitch[di.node])
            {
                Ptr<SwitchNode> sw = DynamicCast<SwitchNode>(g_nodes[di.node]);
                dp = sw->m_dropAdmissionPkts[di.ifIdx];
                db = sw->m_dropAdmissionBytes[di.ifIdx];
            }
            o << di.node << "," << (g_isSwitch[di.node] ? 1 : 0) << "," << di.ifIdx << "," << di.peer << ","
              << di.peerIf << "," << di.link << "," << di.bps / 1e9 << "," << di.delayNs / 1000.0 << ","
              << di.txBytes << "," << di.pauseCount << "," << di.pausedNs / 1000.0 << "," << dp << ","
              << db << "," << di.hdrmGiven / 1024.0 << "," << di.hdrmNeeded / 1024.0 << "\n";
        }
    }
    uint64_t noRoute = 0;
    for (uint32_t i = 0; i < g_nodes.size(); i++)
        if (g_isSwitch[i])
            noRoute += DynamicCast<SwitchNode>(g_nodes[i])->m_dropNoRoutePkts;
    {
        std::ofstream o(g_outDir + "/run_info.txt");
        o << "sim_time_ms " << g_simTimeMs << "\n"
          << "wall_seconds " << wall << "\n"
          << "max_rtt_us " << g_maxRttNs / 1000.0 << "\n"
          << "nic_gbps " << nicBps / 1e9 << "\n"
          << "data_packet_wire_bytes " << g_maxDataPkt << "\n"
          << "window " << (winOn ? "bdp" : "off") << "\n"
          << "ecn " << (ecnOn ? "on" : "off") << "\n"
          << "no_route_drops " << noRoute << "\n"
          << "loss_recovery " << (g_lossRecovery == "ours" ? "ours (modified by us)" : "as_received") << "\n"
          << "pfc " << g_pfc << (g_pfc == "on" ? "" : " (ours: lossy where off)") << "\n"
          << (g_testDropFlow >= 0 ? "test_drop flow " + std::to_string((int64_t)g_testDropFlow) + " seq " +
                                        std::to_string(g_testDropSeq) + " dropped_at_us " + JsonLit(g_testDropAtUs) +
                                        " repaired_at_us " + JsonLit(g_testRepairAtUs) + "\n"
                                  : std::string())
          << "feedback_routing " << g_feedbackRouting << "\n"
          << "routing " << g_routing
          << (g_routing == "adaptive_short" ? " (slack " + JsonLit(g_shortSlackUs) + " us: " +
                                                  std::to_string(g_shortKept) + " of " + std::to_string(g_shortAll) +
                                                  " switch next-hop entries kept)"
                                            : std::string())
          << "\n"
          << info.str();
    }
    WriteSummaryJson(wall);
    std::cerr << "longcable: done in " << (int)wall << " s wall" << std::endl;
    Simulator::Destroy();
    return 0;
}
