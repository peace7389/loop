#include "switch-node.h"

#include "ppp-header.h"
#include "qbb-net-device.h"

#include "ns3/boolean.h"
#include "ns3/double.h"
#include "ns3/flow-id-tag.h"
#include "ns3/int-header.h"
#include "ns3/ipv4-header.h"
#include "ns3/ipv4.h"
#include "ns3/packet.h"
#include "ns3/pause-header.h"
#include "ns3/simulator.h"
#include "ns3/uinteger.h"

#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>

namespace ns3
{

TypeId
SwitchNode::GetTypeId(void)
{
    static TypeId tid = TypeId("ns3::SwitchNode")
                            .SetParent<Node>()
                            .AddConstructor<SwitchNode>()
                            .AddAttribute("EcnEnabled",
                                          "Enable ECN marking.",
                                          BooleanValue(false),
                                          MakeBooleanAccessor(&SwitchNode::m_ecnEnabled),
                                          MakeBooleanChecker())
                            .AddAttribute("CcMode",
                                          "CC mode.",
                                          UintegerValue(0),
                                          MakeUintegerAccessor(&SwitchNode::m_ccMode),
                                          MakeUintegerChecker<uint32_t>())
                            .AddAttribute("AckHighPrio",
                                          "Set high priority for ACK/NACK or not",
                                          UintegerValue(0),
                                          MakeUintegerAccessor(&SwitchNode::m_ackHighPrio),
                                          MakeUintegerChecker<uint32_t>())
                            .AddAttribute("MaxRtt",
                                          "Max Rtt of the network",
                                          UintegerValue(9000),
                                          MakeUintegerAccessor(&SwitchNode::m_maxRtt),
                                          MakeUintegerChecker<uint32_t>());
    return tid;
}

SwitchNode::SwitchNode()
{
    m_ecmpSeed = GetId();
    m_node_type = 1;
    m_mmu = CreateObject<SwitchMmu>();
    for (uint32_t i = 0; i < pCnt; i++)
        for (uint32_t j = 0; j < pCnt; j++)
            for (uint32_t k = 0; k < qCnt; k++)
                m_bytes[i][j][k] = 0;
    for (uint32_t i = 0; i < pCnt; i++)
        m_txBytes[i] = 0;
    for (uint32_t i = 0; i < pCnt; i++)
        m_lastPktSize[i] = m_lastPktTs[i] = 0;
    for (uint32_t i = 0; i < pCnt; i++)
        m_u[i] = 0;

    m_routingScheme = 0; // Dor by default: no behavior change unless the driver opts in
    m_torusD = 0;
    m_torusSwitchCount = 0;
    for (int d = 0; d < TORUS_MAX_DIMS; d++)
        m_torusDims[d] = m_torusCoord[d] = 0;
    for (int d = 0; d < TORUS_MAX_DIRS; d++)
        m_dirPort[d] = -1;
    for (uint32_t i = 0; i < pCnt; i++)
        m_portToDir[i] = -1;
    m_torusRng = CreateObject<UniformRandomVariable>();

    m_bubbleEnabled = false;
    m_bubbleReserveR = 1;
    m_bubbleBufferSlots = 0;
    m_bubbleQIndex = 0;
    for (uint32_t i = 0; i < pCnt; i++)
    {
        m_bubbleOccPkts[i] = 0;
        m_bubblePausedPort[i] = false;
    }

    m_leaseEnabled = false;
    m_leaseThresholdBytes = 0;
    m_leaseTtlNs = 0;
    m_leaseRefreshIntervalNs = 0;
    LeaseSentCount = 0;
    LeaseRecvCount = 0;
    for (int a = 0; a < 2 * TORUS_MAX_DIMS; a++)
        for (int b = 0; b < 2 * TORUS_MAX_DIMS; b++)
            m_leaseExpiry[a][b] = 0;

    m_tiebreakEpsilonFrac = 0.0;
    m_tiebreakEpsilonBytes = 0;
    m_reservationLambda = 0.0;
    m_reservationTimeoutNs = 0;

    for (uint32_t i = 0; i < pCnt; i++)
        m_dropAdmissionPkts[i] = m_dropAdmissionBytes[i] = 0;
    m_dropNoRoutePkts = 0;
}

void
SwitchNode::SetFatTreeAdaptive(bool enable)
{
    m_routingScheme = enable ? ROUTING_FATTREE_ADAPTIVE : 0;
}

void
SwitchNode::SetFatTreeAdaptiveShort()
{
    m_routingScheme = ROUTING_FATTREE_ADAPTIVE_SHORT;
}

Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&> SwitchNode::s_forwardHook;
Callback<bool, uint32_t, const CustomHeader&> SwitchNode::s_dropHook;
Callback<void, uint32_t, uint32_t> SwitchNode::s_markHook;
Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&, uint32_t> SwitchNode::s_passHook;
Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&, uint32_t> SwitchNode::s_noRoomHook;

void
SwitchNode::SetFeedbackRouting(uint32_t mode)
{
    m_feedbackRouting = mode;
}

void
SwitchNode::AddShortTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx)
{
    m_shortTable[dstAddr.Get()].push_back(intf_idx);
}

int
SwitchNode::GetOutDevFatTreeAdaptive(const std::vector<int>& nexthops)
{
    // Least queued data bytes wins; uniform random pick among ties (with
    // empty queues every candidate ties, so idle uplinks get an even spray).
    int best[SwitchMmu::pCnt];
    int nBest = 0;
    uint64_t bestBytes = UINT64_MAX;
    for (int port : nexthops)
    {
        uint64_t q = 0;
        for (uint32_t k = 1; k < qCnt; k++)
            q += m_mmu->egress_bytes[port][k];
        if (q < bestBytes)
        {
            bestBytes = q;
            nBest = 0;
        }
        if (q == bestBytes)
            best[nBest++] = port;
    }
    if (nBest == 1)
        return best[0];
    return best[m_torusRng->GetInteger(0, nBest - 1)];
}

void
SwitchNode::ConfigureTorusRouting(uint32_t scheme, const std::vector<int>& dims, int switchCount,
                                  const std::vector<int>& coord)
{
    NS_ASSERT_MSG((int)dims.size() <= TORUS_MAX_DIMS,
                   "torus has " << dims.size() << " dimensions, exceeds TORUS_MAX_DIMS="
                                 << TORUS_MAX_DIMS);
    NS_ASSERT(dims.size() == coord.size());
    m_routingScheme = scheme;
    m_torusD = (int)dims.size();
    for (int d = 0; d < m_torusD; d++)
    {
        m_torusDims[d] = dims[d];
        m_torusCoord[d] = coord[d];
    }
    m_torusSwitchCount = switchCount;
}

void
SwitchNode::SetTorusDirectionPort(int direction, uint32_t ifIndex)
{
    NS_ASSERT(direction >= 0 && direction < TORUS_MAX_DIRS);
    m_dirPort[direction] = (int)ifIndex;
    NS_ASSERT(ifIndex < pCnt);
    m_portToDir[ifIndex] = direction;
}

void
SwitchNode::ConfigureTiebreak(double epsilonFrac, uint32_t epsilonBytes)
{
    m_tiebreakEpsilonFrac = epsilonFrac;
    m_tiebreakEpsilonBytes = epsilonBytes;
}

void
SwitchNode::ConfigureReservation(double lambda, uint64_t timeoutNs)
{
    m_reservationLambda = lambda;
    m_reservationTimeoutNs = timeoutNs;
}

int
SwitchNode::WeightedTiebreak(const int* candDir, const double* cost, int nCand, double epsFrac,
                             uint32_t epsBytes)
{
    NS_ASSERT(nCand > 0);
    double minCost = cost[0];
    for (int i = 1; i < nCand; i++)
        if (cost[i] < minCost)
            minCost = cost[i];
    double threshold = minCost * (1.0 + epsFrac) + (double)epsBytes;

    int nearIdx[2 * TORUS_MAX_DIMS];
    double weight[2 * TORUS_MAX_DIMS];
    int nNear = 0;
    double totalWeight = 0.0;
    for (int i = 0; i < nCand; i++)
    {
        if (cost[i] <= threshold)
        {
            nearIdx[nNear] = i;
            weight[nNear] = 1.0 / (cost[i] + 1.0);
            totalWeight += weight[nNear];
            nNear++;
        }
    }
    static uint64_t s_calls = 0, s_ties = 0;
    s_calls++;
    if (nNear <= 1)
    {
        if (getenv("TIEBREAK_DEBUG") && (s_calls % 100000 == 0))
            std::cerr << "TIEBREAK calls=" << s_calls << " ties=" << s_ties << "\n";
        return nearIdx[0];
    }
    s_ties++;
    double r = m_torusRng->GetValue(0.0, totalWeight);
    if (getenv("TIEBREAK_DEBUG") && s_ties <= 5)
        std::cerr << "TIE#" << s_ties << " r=" << r << " totalWeight=" << totalWeight << "\n";
    double acc = 0;
    for (int i = 0; i < nNear; i++)
    {
        acc += weight[i];
        if (r <= acc)
            return nearIdx[i];
    }
    return nearIdx[nNear - 1];
}

uint64_t
SwitchNode::FlowKeyHash(uint32_t sip, uint32_t dip, uint16_t sport, uint16_t dport)
{
    // Simple 64-bit combine; collisions would only ever mis-attribute
    // reservation bookkeeping between two flows sharing a hash, which is a
    // (rare) efficiency/accuracy artifact of this local heuristic, never a
    // correctness/deadlock issue.
    uint64_t h = ((uint64_t)sip << 32) ^ (uint64_t)dip;
    h ^= ((uint64_t)sport << 16) ^ (uint64_t)dport;
    h *= 0x9E3779B97F4A7C15ULL;
    return h;
}

double
SwitchNode::ReservedBytes(int dir, uint64_t now) const
{
    double sum = 0.0;
    double horizonS = (double)m_reservationTimeoutNs / 1e9;
    const auto& table = m_reservation[dir];
    for (const auto& kv : table)
    {
        if (kv.second.expiryNs > now)
            sum += kv.second.rateBps * horizonS;
    }
    return sum;
}

void
SwitchNode::RefreshReservation(int dir, uint64_t flowKey, uint32_t pktBytes, uint64_t now)
{
    auto& table = m_reservation[dir];
    auto it = table.find(flowKey);
    if (it == table.end())
    {
        // First packet of this flow seen at this egress port: no timing
        // baseline yet, so seed the EWMA with a conservative one-packet-per-
        // microsecond guess (~1e9 B/s); it corrects itself within a handful
        // of packets via the EWMA below, and only ever feeds into OTHER
        // flows' routing decisions (never this flow's own, already-chosen,
        // candidate), so a rough initial guess is cheap to get wrong.
        ReservationEntry e;
        e.rateBps = (double)pktBytes / 1e-6;
        e.lastTimeNs = now;
        e.expiryNs = now + m_reservationTimeoutNs;
        table[flowKey] = e;
        return;
    }
    ReservationEntry& e = it->second;
    if (now > e.lastTimeNs)
    {
        double instRateBps = (double)pktBytes / ((double)(now - e.lastTimeNs) / 1e9);
        const double alpha = 0.3;
        e.rateBps = alpha * instRateBps + (1.0 - alpha) * e.rateBps;
    }
    e.lastTimeNs = now;
    e.expiryNs = now + m_reservationTimeoutNs;
}

void
SwitchNode::ConfigureBubble(uint32_t reserveR, uint32_t bufferSlots, uint32_t bubbleQIndex)
{
    m_bubbleEnabled = true;
    m_bubbleReserveR = reserveR;
    m_bubbleBufferSlots = bufferSlots;
    m_bubbleQIndex = bubbleQIndex;
}

bool
SwitchNode::BubbleIsEntering(uint32_t inDev, uint32_t egressPort) const
{
    // outDim: direction 2*d/2*d+1 -> dimension d, for any D (generalizes the
    // old fixed PX/MX->0, PY/MY->1, PZ/MZ->2 ordering); the host direction
    // (2*D) is handled by the caller (bubble does not apply to the final
    // host-delivery hop).
    int outDir = m_portToDir[egressPort];
    NS_ASSERT_MSG(outDir >= 0 && outDir < TorusHostDir(),
                   "BubbleIsEntering called on a non-torus-direction egress port");
    int outDim = outDir / 2;

    int inDir = m_portToDir[inDev]; // -1 for an unregistered port; host ingress maps to
                                      // TorusHostDir() itself, handled below as "always entering"
    if (inDir < 0 || inDir == TorusHostDir())
        return true; // fresh host injection: always an entry
    int inDim = inDir / 2;
    return inDim != outDim; // same dimension => continuing; different => a turn (entry)
}

namespace
{
// Ingress ports structurally capable of sending ENTERING traffic toward
// egress direction outDir, under strict X-then-Y-then-Z dimension order: the
// host (always), plus both ports of every STRICTLY LOWER dimension (nothing
// can ever turn into a lower dimension once it has moved on, so e.g. only
// the host can enter the X ring; the Y ring can additionally be entered by a
// packet that just finished its X run; the Z ring by one that just finished
// X or Y). Returns direction indices (0..5); host is handled separately by
// the caller since it isn't registered via m_dirPort for a specific X/Y/Z
// slot beyond TORUS_DIR_HOST itself.
void
EnteringSourceDirs(int outDir, std::vector<int>& dirs)
{
    int dim = outDir / 2;
    for (int d = 0; d < 2 * dim; d++) // both ports of every dimension < dim
        dirs.push_back(d);
}

// The single ingress port a packet CONTINUING toward outDir arrives from:
// the opposite-direction port in the same dimension (PX<->MX, PY<->MY,
// PZ<->MZ), i.e. outDir with its low bit flipped.
int
ContinuingSourceDir(int outDir)
{
    return outDir ^ 1;
}
} // namespace

void
SwitchNode::BubbleAdmit(uint32_t egressPort, bool entering)
{
    m_bubbleOccPkts[egressPort]++;
    uint32_t occ = m_bubbleOccPkts[egressPort];
    uint32_t freeSlots = (occ >= m_bubbleBufferSlots) ? 0 : (m_bubbleBufferSlots - occ);
    uint32_t margin = entering ? (m_bubbleReserveR + 1) : 1;
    if (getenv("BUBBLE_DEBUG"))
        std::cerr << Simulator::Now().GetNanoSeconds() << "ns sw=" << GetId()
                  << " BubbleAdmit port=" << egressPort << " dir=" << m_portToDir[egressPort]
                  << " entering=" << entering << " occ=" << occ << " free=" << freeSlots
                  << " margin=" << margin << "\n";
    if (freeSlots >= margin)
        return;

    // Pause only the ingress ports structurally capable of producing the
    // traffic class that just got blocked, not the whole switch -- an
    // earlier switch-wide version caused a spurious total freeze from the
    // very first burst of a synchronous, tiny-buffer stress run (every port
    // paused on the first violation, with no dequeue ever happening again to
    // trigger resume), which has nothing to do with the actual ring-cycle
    // deadlock this mechanism is supposed to isolate and would have
    // invalidated the empirical test below.
    int outDir = m_portToDir[egressPort];
    std::vector<int> sourceDirs;
    if (freeSlots < m_bubbleReserveR + 1)
        EnteringSourceDirs(outDir, sourceDirs); // entering margin violated: block new entries
    if (freeSlots < 1)
        sourceDirs.push_back(ContinuingSourceDir(outDir)); // truly full: block continuations too

    auto pauseDir = [&](int dir) {
        int port = m_dirPort[dir];
        if (port < 0 || m_bubblePausedPort[port])
            return;
        Ptr<QbbNetDevice> dev = DynamicCast<QbbNetDevice>(GetDevice(port));
        if (!dev)
            return;
        m_bubblePausedPort[port] = true;
        // Deferred via ScheduleNow, not called inline: BubbleAdmit runs
        // nested inside SendToDev, itself invoked from QbbNetDevice::Receive
        // for inDev (and SendToDev is about to SwitchSend on idx too).
        // Calling SendPfc synchronously can re-enter one of those same
        // devices' transmit state machine mid-callback and trip "Must be
        // READY to transmit" -- confirmed by the fact that the existing
        // single-device CheckAndSendPfc (only ever called once, on inDev,
        // never in a multi-device loop) never hits this under identical
        // stress settings. Scheduling at +0 runs after the current call
        // stack unwinds, the standard ns-3 idiom for breaking this kind of
        // reentrancy.
        Simulator::ScheduleNow(&QbbNetDevice::SendPfc, dev, m_bubbleQIndex, 0u);
    };
    pauseDir(TorusHostDir());
    for (int d : sourceDirs)
        pauseDir(d);
}

void
SwitchNode::BubbleOnDequeue(uint32_t egressPort)
{
    if (m_bubbleOccPkts[egressPort] > 0)
        m_bubbleOccPkts[egressPort]--;
    if (getenv("BUBBLE_DEBUG"))
        std::cerr << Simulator::Now().GetNanoSeconds() << "ns sw=" << GetId()
                  << " BubbleOnDequeue port=" << egressPort << " occ=" << m_bubbleOccPkts[egressPort]
                  << "\n";

    // Resume condition: deliberately checks only egressPort itself (not all 6
    // torus egress ports) -- BubbleAdmit's per-packet margin check is the
    // actual safety enforcement (it re-evaluates fresh on every single packet
    // regardless of pause/resume bookkeeping), so this resume decision is
    // only a throughput hint: a premature resume lets an upstream neighbor
    // try sending again, and if some OTHER egress port on this switch is
    // still congested, the very next packet's BubbleAdmit call re-pauses
    // immediately. Requiring all 6 ports to clear simultaneously (tried
    // first) made resume so rare under multi-axis congestion that runs could
    // stall for reasons that were an artifact of this bookkeeping, not a
    // genuine cyclic dependency -- which would have invalidated the
    // empirical deadlock test below by confusing the two.
    uint32_t occ = m_bubbleOccPkts[egressPort];
    uint32_t freeSlots = (occ >= m_bubbleBufferSlots) ? 0 : (m_bubbleBufferSlots - occ);
    bool enteringOk = freeSlots >= m_bubbleReserveR + 1;
    bool continuingOk = freeSlots >= 1;
    if (!continuingOk)
        return; // not even the weaker margin holds yet; nothing to resume

    // Symmetric with BubbleAdmit: resume only the ingress ports structurally
    // capable of feeding egressPort, not every paused port switch-wide (that
    // caused the same kind of spurious-freeze risk pause already had, just
    // from the resume side -- resuming unrelated ports does nothing useful
    // and only adds noise to interpreting the stress test below).
    int outDir = m_portToDir[egressPort];
    std::vector<int> sourceDirs;
    sourceDirs.push_back(ContinuingSourceDir(outDir));
    if (enteringOk)
        EnteringSourceDirs(outDir, sourceDirs);

    // Same reentrancy concern as BubbleAdmit: BubbleOnDequeue runs inside
    // SwitchNotifyDequeue, itself invoked from a device's dequeue/transmit-
    // complete callback chain -- defer the actual PFC resume frames.
    auto resumeDir = [&](int dir) {
        int port = m_dirPort[dir];
        if (port < 0 || !m_bubblePausedPort[port])
            return;
        Ptr<QbbNetDevice> dev = DynamicCast<QbbNetDevice>(GetDevice(port));
        if (!dev)
            return;
        m_bubblePausedPort[port] = false;
        Simulator::ScheduleNow(&QbbNetDevice::SendPfc, dev, m_bubbleQIndex, 1u);
    };
    if (enteringOk)
        resumeDir(TorusHostDir());
    for (int d : sourceDirs)
        resumeDir(d);
}

namespace
{
// Signed minimal-offset magnitude a->b on a ring of size k; mirrors
// MinOffsetDelta() in scratch/torus/torus-rdma.cc and tools/torus_common.py's
// Torus.min_offset so all three agree on tie detection.
int
TorusMinOffsetDelta(int a, int b, int k)
{
    int delta = ((b - a) % k + k) % k;
    return delta;
}

// Productive directions from an arbitrary D-dimensional torus coordinate sc[]
// toward dc[]: every dimension that still differs, in whichever direction(s)
// are minimal (both, on an exact k/2 tie). Used both for a switch's own
// routing decision and, for the Lease scheme, to predict a NEIGHBOR's
// productive-direction set without needing to ask it -- this is pure
// coordinate math, identical regardless of which switch evaluates it.
// Direction encoding: 2*dim is "+1 in dim", 2*dim+1 is "-1 in dim" (matches
// tools/torus_common.py and the Direction enum in torus-rdma.cc exactly,
// including reproducing the old fixed PX=0..MZ=5 encoding bit-for-bit when
// D==3). Returns direction codes only, no weights, since Lease only needs to
// test set membership, not sample from a distribution. outDirs must have
// room for at least 2*D entries.
void
ProductiveDirs(int D, const int sc[], const int dc[], const int K[], int outDirs[], int& n)
{
    n = 0;
    for (int dim = 0; dim < D; dim++)
    {
        if (sc[dim] == dc[dim])
            continue;
        int k = K[dim];
        int delta = TorusMinOffsetDelta(sc[dim], dc[dim], k);
        if (delta == k - delta)
        {
            outDirs[n++] = 2 * dim;
            outDirs[n++] = 2 * dim + 1;
        }
        else if (delta < k - delta)
            outDirs[n++] = 2 * dim;
        else
            outDirs[n++] = 2 * dim + 1;
    }
}

// Neighbor coordinates one step from c[] in torus direction dir (wrapping).
// nc[] must have room for D entries; may alias c[] (writes a copy first).
void
NeighborCoords(int D, const int c[], const int K[], int dir, int nc[])
{
    for (int i = 0; i < D; i++)
        nc[i] = c[i];
    int dim = dir / 2;
    if (dim >= D)
        return; // host direction or out of range: no coordinate change
    int k = K[dim];
    if (dir % 2 == 0)
        nc[dim] = (c[dim] + 1) % k;
    else
        nc[dim] = (c[dim] - 1 + k) % k;
}
} // namespace

void
SwitchNode::ConfigureLease(uint32_t thresholdBytes, uint64_t ttlNs, uint64_t refreshIntervalNs)
{
    m_leaseEnabled = true;
    m_leaseThresholdBytes = thresholdBytes;
    m_leaseTtlNs = ttlNs;
    m_leaseRefreshIntervalNs = refreshIntervalNs;
    Simulator::Schedule(NanoSeconds(refreshIntervalNs), &SwitchNode::LeaseCheckTick, this);
}

void
SwitchNode::LeaseCheckTick()
{
    // Periodic refresh while still congested, no explicit "cleared" message:
    // the receiver just lets a lease expire by timeout if it stops being
    // refreshed. This avoids a release-message race (a release packet
    // reordered/delayed past a later notify, or lost, would otherwise leave
    // the receiver stuck thinking a long-cleared link is still congested
    // forever) -- the same philosophy the project's original Lease sketch
    // used for flow-level path reservations, reused here for link-level
    // congestion notification.
    for (int d = 0; d < 2 * m_torusD; d++)
    {
        int port = m_dirPort[d];
        if (port < 0)
            continue;
        uint64_t bytes = 0;
        for (uint32_t q = 0; q < qCnt; q++)
            bytes += m_mmu->egress_bytes[port][q];
        if (bytes >= m_leaseThresholdBytes)
        {
            Ptr<QbbNetDevice> dev = DynamicCast<QbbNetDevice>(GetDevice(port));
            if (dev)
            {
                dev->SendLeaseNotify((uint8_t)d, (uint32_t)bytes);
                LeaseSentCount++;
            }
        }
    }
    Simulator::Schedule(NanoSeconds(m_leaseRefreshIntervalNs), &SwitchNode::LeaseCheckTick, this);
}

void
SwitchNode::ReceiveLeaseNotify(uint32_t ifIndex, uint8_t congestedDir, uint32_t qlenBytes)
{
    int fromDir = m_portToDir[ifIndex];
    if (fromDir < 0 || fromDir >= TorusHostDir() || congestedDir >= 2 * m_torusD)
        return; // not a registered torus-direction port, or malformed -- ignore defensively
    m_leaseExpiry[fromDir][congestedDir] = Simulator::Now().GetNanoSeconds() + m_leaseTtlNs;
    LeaseRecvCount++;
}

int
SwitchNode::GetOutDevTorus(CustomHeader& ch, uint32_t pktBytes)
{
    // Destination host's IP encodes its own ns-3 node id in bits [8:24)
    // (see the driver's host-IP comment); host node ids are switchCount..
    // switchCount+nHosts-1, and the topology generator always attaches host
    // index i to switch i, so subtracting switchCount recovers the
    // destination switch's id directly.
    uint32_t destNodeId = (ch.dip >> 8) & 0xffff;
    int destSwitch = (int)destNodeId - m_torusSwitchCount;
    NS_ASSERT_MSG(destSwitch >= 0 && destSwitch < m_torusSwitchCount,
                   "torus routing: destination IP does not decode to a valid host node id");

    // Mixed-radix decode, dimension 0 fastest-varying -- matches
    // tools/torus_common.py's Torus.coords() exactly.
    int dc[TORUS_MAX_DIMS];
    {
        int rem = destSwitch;
        for (int dim = 0; dim < m_torusD; dim++)
        {
            dc[dim] = rem % m_torusDims[dim];
            rem /= m_torusDims[dim];
        }
    }

    bool isDest = true;
    for (int dim = 0; dim < m_torusD; dim++)
        if (dc[dim] != m_torusCoord[dim])
        {
            isDest = false;
            break;
        }
    if (isDest)
        return m_dirPort[TorusHostDir()];

    const int* sc = m_torusCoord;
    const int* K = m_torusDims;

    // Productive directions: any dimension that still differs, in whichever
    // direction(s) are minimal (both, on an exact tie), weighted by the
    // remaining offset magnitude in that dimension.
    int candDir[2 * TORUS_MAX_DIMS];
    double candWeight[2 * TORUS_MAX_DIMS];
    int nCand = 0;
    for (int dim = 0; dim < m_torusD; dim++)
    {
        if (sc[dim] == dc[dim])
            continue;
        int k = K[dim];
        int delta = TorusMinOffsetDelta(sc[dim], dc[dim], k);
        int rem = delta;
        if (delta == k - delta)
        { // exact tie: both directions are productive
            candDir[nCand] = 2 * dim;
            candWeight[nCand] = (double)rem;
            nCand++;
            candDir[nCand] = 2 * dim + 1;
            candWeight[nCand] = (double)rem;
            nCand++;
        }
        else if (delta < k - delta)
        {
            candDir[nCand] = 2 * dim;
            candWeight[nCand] = (double)delta;
            nCand++;
        }
        else
        {
            rem = k - delta;
            candDir[nCand] = 2 * dim + 1;
            candWeight[nCand] = (double)rem;
            nCand++;
        }
    }
    NS_ASSERT_MSG(nCand > 0, "torus routing: no productive direction found for a non-host destination");

    int chosen = candDir[0];
    if (m_routingScheme == 1)
    { // Spray: random productive direction, weighted by remaining offset
        double total = 0;
        for (int i = 0; i < nCand; i++)
            total += candWeight[i];
        double r = m_torusRng->GetValue(0.0, total);
        double acc = 0;
        for (int i = 0; i < nCand; i++)
        {
            acc += candWeight[i];
            if (r <= acc)
            {
                chosen = candDir[i];
                break;
            }
        }
    }
    else if (m_routingScheme == 5)
    { // Lease: Adaptive's shortest-egress-queue tie-break, plus a genuine
        // 2-hop lookahead -- a candidate toward neighbor N is deprioritized
        // if U holds an unexpired lease saying one of N's OWN predicted
        // productive directions toward this same destination is congested.
        // N's predicted directions are computed locally from pure torus
        // coordinate math (U already knows N's coordinates, being one step
        // away in a known direction); U never has to ask N what it would
        // do. Always falls back to considering every candidate (by local
        // queue length alone, same as Adaptive) if ALL candidates happen to
        // be lease-blocked, so this can never produce a dead end.
        uint64_t now = Simulator::Now().GetNanoSeconds();
        bool blocked[2 * TORUS_MAX_DIMS] = {false};
        bool anyUnblocked = false;
        for (int i = 0; i < nCand; i++)
        {
            int dir = candDir[i];
            int nc[TORUS_MAX_DIMS];
            NeighborCoords(m_torusD, sc, K, dir, nc);
            bool nbrIsDest = true;
            for (int dim = 0; dim < m_torusD; dim++)
                if (nc[dim] != dc[dim])
                {
                    nbrIsDest = false;
                    break;
                }
            if (nbrIsDest)
                continue; // neighbor IS the destination switch: always deliverable, never block
            int nbrDirs[2 * TORUS_MAX_DIMS];
            int nNbr = 0;
            ProductiveDirs(m_torusD, nc, dc, K, nbrDirs, nNbr);
            for (int j = 0; j < nNbr; j++)
            {
                if (m_leaseExpiry[dir][nbrDirs[j]] > now)
                {
                    blocked[i] = true;
                    break;
                }
            }
            if (!blocked[i])
                anyUnblocked = true;
        }
        uint64_t bestBytes = UINT64_MAX;
        for (int i = 0; i < nCand; i++)
        {
            if (anyUnblocked && blocked[i])
                continue;
            uint32_t port = (uint32_t)m_dirPort[candDir[i]];
            uint64_t bytes = 0;
            for (uint32_t q = 0; q < qCnt; q++)
                bytes += m_mmu->egress_bytes[port][q];
            if (bytes < bestBytes)
            {
                bestBytes = bytes;
                chosen = candDir[i];
            }
        }
    }
    else if (m_routingScheme == 6)
    { // Experiment A: Adaptive-RandomTiebreak -- identical candidate cost
        // (local egress queue occupancy) to Adaptive, but a weighted-random
        // sample over every candidate within epsilon of the minimum cost
        // replaces Adaptive's deterministic first-found-wins tie-break. Not
        // flow-pinned (per-packet, like Spray/Adaptive/Lease): this tests
        // whether herding, not genuine contention, explains part of
        // Adaptive's gap to Oracle.
        double cost[2 * TORUS_MAX_DIMS];
        for (int i = 0; i < nCand; i++)
        {
            uint32_t port = (uint32_t)m_dirPort[candDir[i]];
            uint64_t bytes = 0;
            for (uint32_t q = 0; q < qCnt; q++)
                bytes += m_mmu->egress_bytes[port][q];
            cost[i] = (double)bytes;
        }
        int idx = WeightedTiebreak(candDir, cost, nCand, m_tiebreakEpsilonFrac, m_tiebreakEpsilonBytes);
        chosen = candDir[idx];
    }
    else if (m_routingScheme == 7)
    { // Experiment B: Reservation-weighted Adaptive -- see ReservedBytes()/
        // RefreshReservation()/the member comments above for the scoped-down
        // local reservation ledger. The path is pinned per flow at this
        // switch's FIRST packet for that flow (no Spray-style per-packet
        // reordering tax); cost/tie-break only run on that first packet.
        uint32_t sport = 0, dport = 0;
        if (ch.l3Prot == 0x11)
        {
            sport = ch.udp.sport;
            dport = ch.udp.dport;
        }
        else if (ch.l3Prot == 0xFC || ch.l3Prot == 0xFD)
        {
            sport = ch.ack.sport;
            dport = ch.ack.dport;
        }
        else if (ch.l3Prot == 0x6)
        {
            sport = ch.tcp.sport;
            dport = ch.tcp.dport;
        }
        uint64_t flowKey = FlowKeyHash(ch.sip, ch.dip, (uint16_t)sport, (uint16_t)dport);
        uint64_t now = Simulator::Now().GetNanoSeconds();

        auto pinIt = m_flowPin.find(flowKey);
        if (pinIt != m_flowPin.end())
        {
            chosen = pinIt->second;
        }
        else
        {
            double cost[2 * TORUS_MAX_DIMS];
            for (int i = 0; i < nCand; i++)
            {
                uint32_t port = (uint32_t)m_dirPort[candDir[i]];
                uint64_t bytes = 0;
                for (uint32_t q = 0; q < qCnt; q++)
                    bytes += m_mmu->egress_bytes[port][q];
                double reserved = ReservedBytes(candDir[i], now);
                cost[i] = (double)bytes + m_reservationLambda * reserved;
                if (getenv("RES_DEBUG"))
                    std::cerr << "RES sw=" << GetId() << " t=" << now << " nCand=" << nCand
                              << " dir=" << candDir[i] << " bytes=" << bytes
                              << " reserved=" << reserved << " lambda=" << m_reservationLambda
                              << " cost=" << cost[i] << "\n";
            }
            int idx =
                WeightedTiebreak(candDir, cost, nCand, m_tiebreakEpsilonFrac, m_tiebreakEpsilonBytes);
            chosen = candDir[idx];
            m_flowPin[flowKey] = chosen;
            if (getenv("RES_DEBUG"))
                std::cerr << "PIN sw=" << GetId() << " flowKey=" << flowKey << " chosen=" << chosen
                          << "\n";
        }
        RefreshReservation(chosen, flowKey, pktBytes, now);
    }
    else
    { // Adaptive: productive direction with the shortest egress queue
        // (sum of SwitchMmu's per-queue egress byte occupancy across all 8
        // priority classes on that port -- cheap, already-maintained
        // admission-control state, no new sampling machinery needed).
        uint64_t bestBytes = UINT64_MAX;
        for (int i = 0; i < nCand; i++)
        {
            uint32_t port = (uint32_t)m_dirPort[candDir[i]];
            uint64_t bytes = 0;
            for (uint32_t q = 0; q < qCnt; q++)
                bytes += m_mmu->egress_bytes[port][q];
            if (bytes < bestBytes)
            {
                bestBytes = bytes;
                chosen = candDir[i];
            }
        }
    }
    return m_dirPort[chosen];
}

int
SwitchNode::GetOutDev(Ptr<const Packet> p, CustomHeader& ch)
{
    if (m_routingScheme != 0 && m_routingScheme != ROUTING_FATTREE_ADAPTIVE &&
        m_routingScheme != ROUTING_FATTREE_ADAPTIVE_SHORT)
        return GetOutDevTorus(ch, p->GetSize());

    // look up entries
    auto entry = m_rtTable.find(ch.dip);

    // no matching entry
    if (entry == m_rtTable.end())
        return -1;

    // entry found; scheme 9 narrows it to the near-shortest next hops, and
    // so does scheme 8 for feedback when its feedback takes the short routes
    const std::vector<int>* cand = &entry->second;
    bool isData = ch.l3Prot == 0x11;
    if (m_routingScheme == ROUTING_FATTREE_ADAPTIVE_SHORT ||
        (m_routingScheme == ROUTING_FATTREE_ADAPTIVE && !isData && m_feedbackRouting == 2))
    {
        auto s = m_shortTable.find(ch.dip);
        if (s != m_shortTable.end() && !s->second.empty())
            cand = &s->second;
    }
    const std::vector<int>& nexthops = *cand;

    // Fat-tree adaptive (schemes 8 and 9): data packets (UDP = RDMA data),
    // and feedback too when it is routed like data; everything else falls
    // through to the per-flow hash below.
    if ((m_routingScheme == ROUTING_FATTREE_ADAPTIVE || m_routingScheme == ROUTING_FATTREE_ADAPTIVE_SHORT) &&
        (isData || m_feedbackRouting == 1) && nexthops.size() > 1)
        return GetOutDevFatTreeAdaptive(nexthops);

    // pick one next hop based on hash
    union {
        uint8_t u8[4 + 4 + 2 + 2];
        uint32_t u32[3];
    } buf;

    buf.u32[0] = ch.sip;
    buf.u32[1] = ch.dip;
    if (ch.l3Prot == 0x6)
        buf.u32[2] = ch.tcp.sport | ((uint32_t)ch.tcp.dport << 16);
    else if (ch.l3Prot == 0x11)
        buf.u32[2] = ch.udp.sport | ((uint32_t)ch.udp.dport << 16);
    else if (ch.l3Prot == 0xFC || ch.l3Prot == 0xFD)
        buf.u32[2] = ch.ack.sport | ((uint32_t)ch.ack.dport << 16);
    else if (ch.l3Prot == 0xFF) // our notice of its own: as the flow's acknowledgement (RdmaHw::SendOwnNotice)
        buf.u32[2] = ch.cnp.qfb | ((uint32_t)ch.cnp.fid << 16);

    uint32_t idx = EcmpHash(buf.u8, 12, m_ecmpSeed) % nexthops.size();
    return nexthops[idx];
}

void
SwitchNode::CheckAndSendPfc(uint32_t inDev, uint32_t qIndex)
{
    Ptr<QbbNetDevice> device = DynamicCast<QbbNetDevice>(GetDevice(inDev));
    if (m_mmu->CheckShouldPause(inDev, qIndex))
    {
        device->SendPfc(qIndex, 0);
        m_mmu->SetPause(inDev, qIndex);
    }
}

void
SwitchNode::CheckAndSendResume(uint32_t inDev, uint32_t qIndex)
{
    Ptr<QbbNetDevice> device = DynamicCast<QbbNetDevice>(GetDevice(inDev));
    if (m_mmu->CheckShouldResume(inDev, qIndex))
    {
        device->SendPfc(qIndex, 1);
        m_mmu->SetResume(inDev, qIndex);
    }
}

void
SwitchNode::SendToDev(Ptr<Packet> p, CustomHeader& ch)
{
    if (!s_dropHook.IsNull() && s_dropHook(GetId(), ch))
        return; // dropped for a check (scratch/longcable/ --testDropFlow)
    int idx = GetOutDev(p, ch);
    if (idx >= 0)
    {
        NS_ASSERT_MSG(GetDevice(idx)->IsLinkUp(),
                      "The routing table look up should return link that is up");

        // determine the qIndex
        uint32_t qIndex;
        if (ch.l3Prot == 0xFF || ch.l3Prot == 0xFE ||
            (m_ackHighPrio && (ch.l3Prot == 0xFD || ch.l3Prot == 0xFC)))
        { // QCN or PFC or NACK, go highest priority
            qIndex = 0;
        }
        else
        {
            qIndex = (ch.l3Prot == 0x06 ? 1 : ch.udp.pg); // if TCP, put to queue 1
        }
        // std::cout << "qIndex is: " << qIndex << std::endl;

        // admission control
        FlowIdTag t;
        p->PeekPacketTag(t);
        uint32_t inDev = t.GetFlowId();
        if (!s_forwardHook.IsNull())
            s_forwardHook(GetId(), inDev, (uint32_t)idx, ch);
        if (!s_passHook.IsNull())
            s_passHook(GetId(), inDev, (uint32_t)idx, ch, p->GetSize());
        if (qIndex != 0)
        { // not highest priority
            if (m_mmu->CheckIngressAdmission(inDev, qIndex, p->GetSize()) &&
                m_mmu->CheckEgressAdmission(idx, qIndex, p->GetSize()))
            { // Admission control
                m_mmu->UpdateIngressAdmission(inDev, qIndex, p->GetSize());
                m_mmu->UpdateEgressAdmission(idx, qIndex, p->GetSize());
            }
            else
            {
                m_dropAdmissionPkts[inDev]++;
                m_dropAdmissionBytes[inDev] += p->GetSize();
                if (!s_noRoomHook.IsNull())
                    s_noRoomHook(GetId(), inDev, (uint32_t)idx, ch, p->GetSize());
                return; // Drop
            }
            if (m_bubbleEnabled && qIndex == m_bubbleQIndex)
            {
                // Bubble's own admission/pause logic replaces the ordinary
                // MMU-threshold-triggered CheckAndSendPfc for this dedicated
                // class -- both write to the same underlying pause state, and
                // the MMU's byte-threshold resume condition knows nothing
                // about the bubble margin, so letting both drive the same
                // qIndex would let one mechanism erroneously resume a link
                // the other paused for ring-safety reasons.
                int outDir = m_portToDir[idx];
                if (outDir >= 0 && outDir < TorusHostDir())
                {
                    // Not a final host-delivery hop -- bubble applies.
                    bool entering = BubbleIsEntering(inDev, (uint32_t)idx);
                    BubbleAdmit((uint32_t)idx, entering);
                }
            }
            else
            {
                CheckAndSendPfc(inDev, qIndex);
            }
        }
        m_bytes[inDev][idx][qIndex] += p->GetSize();
        Ptr<QbbNetDevice> device = DynamicCast<QbbNetDevice>(GetDevice(idx));
        device->SwitchSend(qIndex, p, ch);
    }
    else
    {
        m_dropNoRoutePkts++;
        return; // Drop
    }
}

uint32_t
SwitchNode::EcmpHash(const uint8_t* key, size_t len, uint32_t seed)
{
    uint32_t h = seed;
    if (len > 3)
    {
        const uint32_t* key_x4 = (const uint32_t*)key;
        size_t i = len >> 2;
        do
        {
            uint32_t k = *key_x4++;
            k *= 0xcc9e2d51;
            k = (k << 15) | (k >> 17);
            k *= 0x1b873593;
            h ^= k;
            h = (h << 13) | (h >> 19);
            h += (h << 2) + 0xe6546b64;
        } while (--i);
        key = (const uint8_t*)key_x4;
    }
    if (len & 3)
    {
        size_t i = len & 3;
        uint32_t k = 0;
        key = &key[i - 1];
        do
        {
            k <<= 8;
            k |= *key--;
        } while (--i);
        k *= 0xcc9e2d51;
        k = (k << 15) | (k >> 17);
        k *= 0x1b873593;
        h ^= k;
    }
    h ^= len;
    h ^= h >> 16;
    h *= 0x85ebca6b;
    h ^= h >> 13;
    h *= 0xc2b2ae35;
    h ^= h >> 16;
    return h;
}

void
SwitchNode::SetEcmpSeed(uint32_t seed)
{
    m_ecmpSeed = seed;
}

void
SwitchNode::AddTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx)
{
    uint32_t dip = dstAddr.Get();
    m_rtTable[dip].push_back(intf_idx);
}

void
SwitchNode::ClearTable()
{
    m_rtTable.clear();
    m_shortTable.clear();
}

// This function can only be called in switch mode
bool
SwitchNode::SwitchReceiveFromDevice(Ptr<NetDevice> device, Ptr<Packet> packet, CustomHeader& ch)
{
    SendToDev(packet, ch);
    return true;
}

void
SwitchNode::SwitchNotifyDequeue(uint32_t ifIndex, uint32_t qIndex, Ptr<Packet> p)
{
    FlowIdTag t;
    p->PeekPacketTag(t);
    if (qIndex != 0)
    {
        uint32_t inDev = t.GetFlowId();
        m_mmu->RemoveFromIngressAdmission(inDev, qIndex, p->GetSize());
        m_mmu->RemoveFromEgressAdmission(ifIndex, qIndex, p->GetSize());
        m_bytes[inDev][ifIndex][qIndex] -= p->GetSize();
        if (m_ecnEnabled)
        {
            bool egressCongested = m_mmu->ShouldSendCN(ifIndex, qIndex);
            if (egressCongested)
            {
                PppHeader ppp;
                Ipv4Header h;
                p->RemoveHeader(ppp);
                p->RemoveHeader(h);
                h.SetEcn((Ipv4Header::EcnType)0x03);
                p->AddHeader(h);
                p->AddHeader(ppp);
                if (!s_markHook.IsNull())
                    s_markHook(GetId(), ifIndex);
            }
        }
        // CheckAndSendPfc(inDev, qIndex);
        if (m_bubbleEnabled && qIndex == m_bubbleQIndex)
        {
            int outDir = m_portToDir[ifIndex];
            if (outDir >= 0 && outDir < TorusHostDir())
                BubbleOnDequeue(ifIndex);
        }
        else
        {
            CheckAndSendResume(inDev, qIndex);
        }
    }
    if (1)
    {
        uint8_t* buf = new uint8_t[p->GetSize()];
        p->CopyData(buf, p->GetSize());
        if (buf[PppHeader::GetStaticSize() + 9] == 0x11)
        { // udp packet
            IntHeader* ih = (IntHeader*)&buf[PppHeader::GetStaticSize() + 20 + 8 +
                                             6]; // ppp, ip, udp, SeqTs, INT
            Ptr<QbbNetDevice> dev = DynamicCast<QbbNetDevice>(GetDevice(ifIndex));
            if (m_ccMode == 3)
            { // HPCC
                ih->PushHop(Simulator::Now().GetTimeStep(),
                            m_txBytes[ifIndex],
                            dev->GetQueue()->GetNBytesTotal(),
                            dev->GetDataRate().GetBitRate());
            }
            else if (m_ccMode == 10)
            { // HPCC-PINT
                uint64_t t = Simulator::Now().GetTimeStep();
                uint64_t dt = t - m_lastPktTs[ifIndex];
                if (dt > m_maxRtt)
                    dt = m_maxRtt;
                uint64_t B = dev->GetDataRate().GetBitRate() / 8; // Bps
                uint64_t qlen = dev->GetQueue()->GetNBytesTotal();
                double newU;

                /**************************
                 * approximate calc
                 *************************/
                int b = 20, m = 16, l = 20; // see log2apprx's paremeters
                int sft = logres_shift(b, l);
                double fct = 1 << sft;               // (multiplication factor corresponding to sft)
                double log_T = log2(m_maxRtt) * fct; // log2(T)*fct
                double log_B = log2(B) * fct;        // log2(B)*fct
                double log_1e9 = log2(1e9) * fct;    // log2(1e9)*fct
                double qterm = 0;
                double byteTerm = 0;
                double uTerm = 0;
                if ((qlen >> 8) > 0)
                {
                    int log_dt = log2apprx(dt, b, m, l);          // ~log2(dt)*fct
                    int log_qlen = log2apprx(qlen >> 8, b, m, l); // ~log2(qlen / 256)*fct
                    qterm = pow(2, (log_dt + log_qlen + log_1e9 - log_B - 2 * log_T) / fct) * 256;
                    // 2^((log2(dt)*fct+log2(qlen/256)*fct+log2(1e9)*fct-log2(B)*fct-2*log2(T)*fct)/fct)*256
                    // ~= dt*qlen*1e9/(B*T^2)
                }
                if (m_lastPktSize[ifIndex] > 0)
                {
                    int byte = m_lastPktSize[ifIndex];
                    int log_byte = log2apprx(byte, b, m, l);
                    byteTerm = pow(2, (log_byte + log_1e9 - log_B - log_T) / fct);
                    // 2^((log2(byte)*fct+log2(1e9)*fct-log2(B)*fct-log2(T)*fct)/fct) ~= byte*1e9 /
                    // (B*T)
                }
                if (m_maxRtt > dt && m_u[ifIndex] > 0)
                {
                    int log_T_dt = log2apprx(m_maxRtt - dt, b, m, l); // ~log2(T-dt)*fct
                    int log_u =
                        log2apprx(int(round(m_u[ifIndex] * 8192)), b, m, l); // ~log2(u*512)*fct
                    uTerm = pow(2, (log_T_dt + log_u - log_T) / fct) / 8192;
                    // 2^((log2(T-dt)*fct+log2(u*512)*fct-log2(T)*fct)/fct)/512 = (T-dt)*u/T
                }
                newU = qterm + byteTerm + uTerm;

#if 0
				/**************************
				 * accurate calc
				 *************************/
				double weight_ewma = double(dt) / m_maxRtt;
				double u;
				if (m_lastPktSize[ifIndex] == 0)
					u = 0;
				else{
					double txRate = m_lastPktSize[ifIndex] / double(dt); // B/ns
					u = (qlen / m_maxRtt + txRate) * 1e9 / B;
				}
				newU = m_u[ifIndex] * (1 - weight_ewma) + u * weight_ewma;
				printf(" %lf\n", newU);
#endif

                /************************
                 * update PINT header
                 ***********************/
                uint16_t power = Pint::encode_u(newU);
                if (power > ih->GetPower())
                    ih->SetPower(power);

                m_u[ifIndex] = newU;
            }
        }
        delete[] buf;
    }
    m_txBytes[ifIndex] += p->GetSize();
    m_lastPktSize[ifIndex] = p->GetSize();
    m_lastPktTs[ifIndex] = Simulator::Now().GetTimeStep();
}

int
SwitchNode::logres_shift(int b, int l)
{
    static int data[] = {0, 0, 1, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4,
                         5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5};
    return l - data[b];
}

int
SwitchNode::log2apprx(int x, int b, int m, int l)
{
    int x0 = x;
    int msb = int(log2(x)) + 1;
    if (msb > m)
    {
        x = (x >> (msb - m) << (msb - m));
#if 0
		x += + (1 << (msb - m - 1));
#else
        int mask = (1 << (msb - m)) - 1;
        if ((x0 & mask) > (rand() & mask))
            x += 1 << (msb - m);
#endif
    }
    return int(log2(x) * (1 << logres_shift(b, l)));
}

// for monitor
/**
 * outoput format:
 * time, sw_id, port_id, q_id, qlen, port_len
 */
void
SwitchNode::PrintSwitchQlen(FILE* qlen_output)
{
    uint32_t n_dev = this->GetNDevices();
    for (uint32_t i = 1; i < n_dev; ++i)
    {
        uint64_t port_len = 0;
        for (uint32_t j = 0; j < qCnt; ++j)
        {
            port_len += m_mmu->egress_bytes[i][j];
        }
        if (port_len == last_port_qlen[i])
        {
            continue;
        }
        for (uint32_t j = 0; j < qCnt; ++j)
        {
            fprintf(qlen_output,
                    "%lu, %u, %u, %u, %lu, %lu\n",
                    Simulator::Now().GetTimeStep(),
                    GetId(),
                    i,
                    j,
                    m_mmu->egress_bytes[i][j],
                    port_len);
            fflush(qlen_output);
        }
        last_port_qlen[i] = port_len;
    }
}

/**
 * outoput format:
 * time, sw_id, port_id, bandwidth
 */
void
SwitchNode::PrintSwitchBw(FILE* bw_output, uint32_t bw_mon_interval)
{
    uint32_t n_dev = this->GetNDevices();
    for (uint32_t i = 1; i < n_dev; ++i)
    {
        if (last_txBytes[i] == m_txBytes[i])
        {
            continue;
        }
        double bw = (m_txBytes[i] - last_txBytes[i]) * 8 * 1e6 / bw_mon_interval; // bit/s
        bw = bw * 1.0 / 1e9;                                                      // Gbps
        fprintf(bw_output, "%lu, %u, %u, %f\n", Simulator::Now().GetTimeStep(), GetId(), i, bw);
        fflush(bw_output);
        last_txBytes[i] = m_txBytes[i];
    }
}

} /* namespace ns3 */
