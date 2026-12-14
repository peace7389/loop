#ifndef SWITCH_NODE_H
#define SWITCH_NODE_H

#include "pint.h"
#include "qbb-net-device.h"
#include "switch-mmu.h"

#include <ns3/node.h>
#include <ns3/random-variable-stream.h>

#include <unordered_map>

namespace ns3
{

class Packet;

// Per-packet torus routing, used by the Spray/Adaptive/Lease schemes (DOR
// keeps using the m_rtTable ECMP lookup below, unchanged). Generalized to
// any number of dimensions D (originally hardcoded to 3): direction 2*d is
// "+1 in dimension d", 2*d+1 is "-1 in dimension d" (d=0..D-1), and
// direction 2*D is the host-facing port -- this matches tools/torus_common.py
// and scratch/torus/torus-rdma.cc's Direction encoding exactly, including
// reproducing the old fixed PX=0/MX=1/PY=2/MY=3/PZ=4/MZ=5/HOST=6 encoding
// bit-for-bit when D==3. TORUS_MAX_DIMS bounds all the fixed-size arrays
// below so per-packet routing stays allocation-free; D is a runtime value
// set once via ConfigureTorusRouting and asserted <= TORUS_MAX_DIMS.
static const int TORUS_MAX_DIMS = 8;
static const int TORUS_MAX_DIRS = 2 * TORUS_MAX_DIMS + 1; // +1 for the host direction slot

class SwitchNode : public Node
{
    static const uint32_t pCnt = 1025; // Number of ports used
    static const uint32_t qCnt = 8;    // Number of queues/priorities used
    uint32_t m_ecmpSeed;
    std::unordered_map<uint32_t, std::vector<int>>
        m_rtTable; // map from ip address (u32) to possible ECMP port (index of dev)
    std::set<uint32_t> active_ports; // record active ports in switch

    // --- torus-aware per-packet routing (Spray / Adaptive / Lease / AdaptiveRandomTiebreak / Reservation) ---
    uint32_t m_routingScheme; // 0 = Dor (m_rtTable lookup, default/unchanged), 1 = Spray, 2 = Adaptive,
                              // 5 = Lease, 6 = AdaptiveRandomTiebreak, 7 = Reservation-weighted,
                              // 8 = fat-tree adaptive (ROUTING_FATTREE_ADAPTIVE, not torus-aware)
    int m_torusD;                        // number of dimensions (runtime; <= TORUS_MAX_DIMS)
    int m_torusDims[TORUS_MAX_DIMS];     // per-dimension sizes
    int m_torusCoord[TORUS_MAX_DIMS];    // this switch's own torus coordinates
    int m_torusSwitchCount;
    int m_dirPort[TORUS_MAX_DIRS];   // interface index per direction (2*D is host); -1 if unset
    int m_portToDir[pCnt]; // reverse of m_dirPort; -1 if this port isn't a registered torus direction
    Ptr<UniformRandomVariable> m_torusRng;

    int TorusHostDir() const
    {
        return 2 * m_torusD;
    }

    int GetOutDevTorus(CustomHeader& ch, uint32_t pktBytes);

    // --- fat-tree per-packet adaptive routing (scheme 8; added for the
    // long-cable fat-tree experiment, scratch/longcable/) ---
    // Not torus-aware at all: it uses the same m_rtTable equal-cost next-hop
    // list as scheme 0, but instead of hashing the flow onto one of them it
    // sends each DATA packet out of whichever candidate port has the fewest
    // data bytes queued right now (m_mmu->egress_bytes, priorities 1..7),
    // picking at random among ports that tie. ACK/NACK/CNP keep the per-flow
    // hash so the reverse path stays fixed. Only local queue state is used:
    // the switch cannot see bytes already in flight on a long cable. Scheme
    // 0 stays the default; the driver opts in via SetFatTreeAdaptive(true).
    static const uint32_t ROUTING_FATTREE_ADAPTIVE = 8;
    int GetOutDevFatTreeAdaptive(const std::vector<int>& nexthops);

    // --- fat-tree adaptive routing over the near-shortest next hops only
    // (scheme 9, "adaptive_short"; added for scratch/longcable/). The same
    // rule as scheme 8 (data packets: least-queued port, random among ties;
    // ACK/NACK/CNP: the per-flow hash), but over m_shortTable: for each
    // destination, the next hops of m_rtTable whose path to it is at most a
    // slack longer (one-way propagation delay) than the shortest path from
    // this switch. The driver computes the delays and fills m_shortTable
    // (AddShortTableEntry); a destination without an entry there uses
    // m_rtTable as scheme 8 does.
    static const uint32_t ROUTING_FATTREE_ADAPTIVE_SHORT = 9;
    std::unordered_map<uint32_t, std::vector<int>> m_shortTable;

    // --- how feedback (ACK/NACK/CNP) is routed under schemes 8 and 9 (added
    // for scratch/longcable/, fault C). 0 = the per-flow hash (as before);
    // 1 = like data (least-queued next hop, random among ties, over the same
    // candidates as data); 2 = short routes (the per-flow hash over
    // m_shortTable, which scheme 9 already uses for everything).
    uint32_t m_feedbackRouting = 0;

    // --- neighbor congestion lease (2-hop lookahead for Adaptive) ---
    // m_routingScheme == 5 selects this: same productive-direction/shortest-
    // egress-queue base logic as Adaptive (routingScheme==2), but a
    // candidate direction toward neighbor N is deprioritized if U holds an
    // unexpired lease saying N's own predicted next hop for this packet's
    // destination is congested. See ConfigureLease/LeaseCheckTick/
    // ReceiveLeaseNotify below for how leases are produced and expire.
    bool m_leaseEnabled;
    uint32_t m_leaseThresholdBytes;
    uint64_t m_leaseTtlNs;
    uint64_t m_leaseRefreshIntervalNs;
    // [neighbor direction from this switch][that neighbor's OWN congested
    // direction] -> absolute expiry time (ns). Bounded (2*TORUS_MAX_DIMS)^2
    // table -- only the 2*D immediate torus neighbors ever report to this
    // switch, and each only ever reports one of its own 2*D directions at a
    // time.
    uint64_t m_leaseExpiry[2 * TORUS_MAX_DIMS][2 * TORUS_MAX_DIMS];
    void LeaseCheckTick();

    // --- Experiment A/B: weighted-random tie-break over near-minimum-cost
    // candidates (torus-routing-protocol-spec.md's deterministic "largest
    // remaining offset" tie-break, replaced by sampling, to test whether
    // Adaptive's gap to Oracle is partly many simultaneously-starting flows
    // deterministically herding onto the identical locally-best link before
    // queue state reflects the convergence). Shared by schemes 6 and 7.
    double m_tiebreakEpsilonFrac;    // relative slack over min cost (e.g. 0.05 = 5%)
    uint32_t m_tiebreakEpsilonBytes; // additive slack over min cost, bytes
    // Returns the index (into candDir/cost) chosen: every candidate within
    // epsFrac*min + epsBytes of the minimum cost is eligible, sampled with
    // probability proportional to 1/(cost+1) (so lower-cost candidates are
    // still favored within the near-min set, not a flat coin flip).
    int WeightedTiebreak(const int* candDir, const double* cost, int nCand, double epsFrac,
                         uint32_t epsBytes);

    // --- Experiment B: local-only reservation ledger + per-flow path pin
    // (torus-routing-protocol-spec.md section 3.4-3.6 RATIONALE, scoped down:
    // no fragments -- the whole flow is pinned once at the first packet seen
    // at this switch, like DOR, so no Spray-style reordering tax; no gossip
    // or control packets -- every switch already sees every packet of every
    // flow that passes through it, so the "reservation" is just a per-
    // egress-port table this switch maintains from packets it has already
    // observed. remaining_duration(e) (section 3.5) is folded into a fixed
    // horizon equal to m_reservationTimeoutNs, so cost(e) = queue_bytes(e) +
    // lambda * reserved_bytes(e), where reserved_bytes(e) = sum over this
    // port's active (non-expired) flow entries of (EWMA rate * horizon) --
    // dimensionally comparable to queue_bytes(e), so lambda is a plain
    // dimensionless weight as the brief's sweep (0, 0.5, 2, ...) expects.
    // "Expiry" with no explicit tail/release message approximates 3.5's
    // timeout release: an entry not refreshed by a live packet within the
    // timeout is dropped from the sum, which happens shortly after a flow
    // completes (or stalls).
    double m_reservationLambda;
    uint64_t m_reservationTimeoutNs;
    struct ReservationEntry
    {
        double rateBps;     // EWMA bytes/sec estimate
        uint64_t lastTimeNs;
        uint64_t expiryNs;
    };
    // Keyed by a 64-bit flow-key hash (sip,dip,sport,dport); one table per
    // torus egress direction (host direction unused).
    std::unordered_map<uint64_t, ReservationEntry> m_reservation[2 * TORUS_MAX_DIMS];
    // Per-flow pinned egress direction at THIS switch (a flow visits a given
    // switch at most once on any minimal path, so one entry per flow here is
    // enough -- no separate per-switch path table needed).
    std::unordered_map<uint64_t, int> m_flowPin;
    static uint64_t FlowKeyHash(uint32_t sip, uint32_t dip, uint16_t sport, uint16_t dport);
    // Sum of (EWMA rate * horizon) over still-valid entries in m_reservation[dir].
    double ReservedBytes(int dir, uint64_t now) const;
    // Creates/refreshes this flow's reservation entry at m_reservation[dir].
    void RefreshReservation(int dir, uint64_t flowKey, uint32_t pktBytes, uint64_t now);

    // --- bubble flow control (spec: torus-routing-protocol-spec.md section 4.2-4.3) ---
    // Stage 1 only: dimension-order (DOR) routing + bubble admission as the
    // sole deadlock-avoidance mechanism, replacing the dateline-via-priority-
    // class scheme (scratch "scheme=bubble-dor"). Routing itself still goes
    // through the ordinary m_rtTable/GetOutDev path (m_routingScheme stays 0);
    // this is purely an additional per-egress-port packet-slot admission
    // check layered on top, gated entirely behind m_bubbleEnabled so it can
    // never affect dor/spray/adaptive/oracle.
    bool m_bubbleEnabled;
    uint32_t m_bubbleReserveR;     // R; entering needs R+1 free slots, continuing needs 1
    uint32_t m_bubbleBufferSlots;  // logical per-port slot budget used only for bubble timing
    uint32_t m_bubbleQIndex;       // dedicated priority class carrying bubble-dor's data traffic
    uint32_t m_bubbleOccPkts[pCnt];     // current logical occupancy (packets) per egress port
    bool m_bubblePausedPort[pCnt];      // which ingress ports are currently bubble-paused

    // True if a packet arriving via ingress port inDev and leaving via egress
    // port egressPort is "entering" a ring (fresh host injection, or a turn
    // into a different dimension) rather than "continuing" straight along the
    // same ring. Both ports must already be registered via
    // SetTorusDirectionPort (reverse-looked-up through m_portToDir).
    bool BubbleIsEntering(uint32_t inDev, uint32_t egressPort) const;
    // Admits one packet onto egressPort's logical slot count and, if the
    // resulting free-slot margin for its entering/continuing class is
    // violated, proactively pauses every ingress port on this switch for
    // m_bubbleQIndex (a conservative, switch-wide gate -- see the
    // implementation comment for why finer per-ingress-port granularity was
    // not attempted in this stage).
    void BubbleAdmit(uint32_t egressPort, bool entering);
    // Called on every dequeue from egressPort; frees one logical slot and,
    // once every one of this switch's 6 torus egress ports again satisfies
    // the (stricter) entering margin, resumes every bubble-paused ingress
    // port.
    void BubbleOnDequeue(uint32_t egressPort);

    // monitor of PFC
    uint32_t m_bytes[pCnt][pCnt][qCnt]; // m_bytes[inDev][outDev][qidx] is the bytes from inDev
                                        // enqueued for outDev at qidx

    uint64_t m_txBytes[pCnt]; // counter of tx bytes

    uint32_t m_lastPktSize[pCnt];
    uint64_t m_lastPktTs[pCnt]; // ns
    double m_u[pCnt];

  protected:
    bool m_ecnEnabled;
    uint32_t m_ccMode;
    uint64_t m_maxRtt;

    uint32_t m_ackHighPrio; // set high priority for ACK/NACK

  private:
    int GetOutDev(Ptr<const Packet>, CustomHeader& ch);
    void SendToDev(Ptr<Packet> p, CustomHeader& ch);
    static uint32_t EcmpHash(const uint8_t* key, size_t len, uint32_t seed);
    void CheckAndSendPfc(uint32_t inDev, uint32_t qIndex);
    void CheckAndSendResume(uint32_t inDev, uint32_t qIndex);

  public:
    Ptr<SwitchMmu> m_mmu;
    uint64_t LeaseSentCount = 0, LeaseRecvCount = 0; // sanity counters, read by the driver for reporting

    // Packets SendToDev throws away, counted for reporting only (the drop
    // behaviour itself is unchanged): admission = the MMU refused it (ingress
    // headroom and shared buffer both full), per ingress port; noRoute = no
    // routing-table entry for the destination.
    uint64_t m_dropAdmissionPkts[pCnt];
    uint64_t m_dropAdmissionBytes[pCnt];
    uint64_t m_dropNoRoutePkts = 0;

    // Fat-tree per-packet adaptive routing (see ROUTING_FATTREE_ADAPTIVE).
    // true -> scheme 8, false -> scheme 0 (per-flow ECMP hash, the default).
    void SetFatTreeAdaptive(bool enable);
    // Scheme 9 (see ROUTING_FATTREE_ADAPTIVE_SHORT); m_shortTable is filled
    // with AddShortTableEntry, next to AddTableEntry.
    void SetFatTreeAdaptiveShort();
    void AddShortTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx);
    // Fault C (scratch/longcable/): 0 hash (as before), 1 like data, 2 short routes.
    void SetFeedbackRouting(uint32_t mode);
    // Called for every packet a switch forwards (node id, ingress port,
    // egress port, header), when set: the driver's per-flow records.
    static Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&> s_forwardHook;
    // Checks only: when set and it returns true, the switch drops the packet (node id, header).
    static Callback<bool, uint32_t, const CustomHeader&> s_dropHook;
    // scratch/longcable/ --probe: when set, told of each data packet this switch marks (node id, egress port),
    // after the mark is set. It only listens.
    static Callback<void, uint32_t, uint32_t> s_markHook;
    // scratch/longcable/ --instrument: when set, told of every packet this switch passes (node id, ingress port, egress port,
    // header, bytes), and of each it has no room for (the same, after it is counted in m_dropAdmissionPkts). They only listen.
    static Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&, uint32_t> s_passHook;
    static Callback<void, uint32_t, uint32_t, uint32_t, const CustomHeader&, uint32_t> s_noRoomHook;

    static TypeId GetTypeId(void);
    SwitchNode();
    void SetEcmpSeed(uint32_t seed);
    void AddTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx);
    void ClearTable();
    bool SwitchReceiveFromDevice(Ptr<NetDevice> device, Ptr<Packet> packet, CustomHeader& ch);
    void SwitchNotifyDequeue(uint32_t ifIndex, uint32_t qIndex, Ptr<Packet> p);

    // Torus-aware per-packet routing setup. scheme: 0=Dor, 1=Spray, 2=Adaptive,
    // 5=Lease, 6=AdaptiveRandomTiebreak, 7=Reservation-weighted. dims/coord are
    // D-element arrays (D = dims.size()); D must be <= TORUS_MAX_DIMS. Driver
    // calls this once per switch after building the topology, instead of (or
    // in addition to, if it ever wants to fall back) populating m_rtTable via
    // AddTableEntry.
    void ConfigureTorusRouting(uint32_t scheme, const std::vector<int>& dims, int switchCount,
                               const std::vector<int>& coord);
    void SetTorusDirectionPort(int direction, uint32_t ifIndex);

    // Enables the weighted-random tie-break (schemes 6 and 7). Call once per
    // switch alongside ConfigureTorusRouting(6 or 7, ...).
    void ConfigureTiebreak(double epsilonFrac, uint32_t epsilonBytes);
    // Enables the local reservation ledger (scheme 7 only). Call once per
    // switch alongside ConfigureTorusRouting(7, ...) and ConfigureTiebreak.
    void ConfigureReservation(double lambda, uint64_t timeoutNs);

    // Enables the bubble admission check (see members above). Call once per
    // switch, after SetTorusDirectionPort has been called for all 7
    // directions (bubble-dor needs m_dirPort/m_portToDir populated even
    // though it keeps routing via m_rtTable, not GetOutDevTorus).
    void ConfigureBubble(uint32_t reserveR, uint32_t bufferSlots, uint32_t bubbleQIndex);

    // Enables the lease mechanism (see members above). Call once per switch
    // after ConfigureTorusRouting(5, ...) and the usual SetTorusDirectionPort
    // calls; starts the periodic LeaseCheckTick self-reschedule.
    void ConfigureLease(uint32_t thresholdBytes, uint64_t ttlNs, uint64_t refreshIntervalNs);
    // Node:: override -- see node.h/node.cc for the no-op default.
    virtual void ReceiveLeaseNotify(uint32_t ifIndex, uint8_t congestedDir, uint32_t qlenBytes) override;

    // for approximate calc in PINT
    int logres_shift(int b, int l);
    int log2apprx(int x, int b, int m, int l); // given x of at most b bits, use most significant m
                                               // bits of x, calc the result in l bits

    // for monitor
    uint64_t last_txBytes[pCnt];   // last sampling of the counter of tx bytes
    uint64_t last_port_qlen[pCnt]; // last sampling of the port length

    /**
     * outoput format:
     * time, sw_id, port_id, q_id, qlen, port_len
     */
    void PrintSwitchQlen(FILE* qlen_output);
    /**
     * outoput format:
     * time, sw_id, port_id, txBytes
     */
    void PrintSwitchBw(FILE* bw_output, uint32_t bw_mon_interval);
};

} /* namespace ns3 */

#endif /* SWITCH_NODE_H */
