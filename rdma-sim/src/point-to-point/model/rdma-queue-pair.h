#ifndef RDMA_QUEUE_PAIR_H
#define RDMA_QUEUE_PAIR_H

#include <ns3/custom-header.h>
#include <ns3/data-rate.h>
#include <ns3/event-id.h>
#include <ns3/int-header.h>
#include <ns3/ipv4-address.h>
#include <ns3/nstime.h>
#include <ns3/object.h>
#include <ns3/packet.h>

#include <map>
#include <vector>

namespace ns3
{

class RdmaQueuePair : public Object
{
  public:
    Time startTime;
    Ipv4Address sip, dip;
    uint16_t sport, dport;
    uint64_t m_size, m_init_size, m_tag;
    uint32_t m_src, m_dest;
    uint64_t snd_nxt, snd_una; // next seq to send (new data only), the lowest cumulatively-unacked seq

    // Falcon-style selective retransmission (replaces go-back-N). Every byte
    // range [seq, seq+size) ever sent but not yet cumulatively acked lives in
    // m_outstanding, keyed by seq, until either snd_una passes it
    // (Acknowledge erases it -- genuinely delivered) or the receiver's SACK
    // bitmap marks it `sacked` (received out-of-order and buffered at the
    // receiver, so it needs no retransmit even though snd_una hasn't caught
    // up to it yet). See RdmaHw::ProcessSack for how entries get sacked and
    // queued for retransmission -- triggered by a confirmed-loss NACK, which
    // the receiver now generates either reactively (a new packet arrival
    // reveals a hole) or proactively on its own per-packet receive timeout
    // (see RdmaRxQueuePair::m_recvTimeoutEvent) when nothing arrives at all.
    // Unlike go-back-N, snd_nxt is never rewound: it is purely "furthest new
    // byte ever sent", and a loss only ever requeues the specific missing
    // range below it.
    struct OutstandingSeg
    {
        uint32_t size;
        Time sentTime;
        bool sacked;
    };

    std::map<uint64_t, OutstandingSeg> m_outstanding;

    // Ranges queued for (re)send, keyed by seq -> size; GetNxtPacket drains
    // this with priority over new data, and it bypasses the send window
    // (IsWinBound) the same way go-back-N's snd_nxt rewind implicitly did --
    // otherwise a lost packet at the head of a full window could never be
    // recovered, since nothing else is allowed to send until it's acked.
    std::map<uint64_t, uint32_t> m_retransmitQueue;
    bool HasPendingRetransmit() const;

    // Our loss-recovery fixes (RdmaHw attribute LossFix; unused when off, i.e. as received).
    // The sender's resend timer: runs while something is unconfirmed, restarts when snd_una moves.
    EventId m_rtoEvent;
    // Go-back-N: where and when the sender last went back (a repeat report within a round trip is ignored).
    uint64_t m_lastGoBackSeq = UINT64_MAX;
    Time m_lastGoBackTime;
    // Selective repeat: never more than this many bytes in flight (the receiver's reorder buffer); 0 = no hold.
    uint64_t m_holdBytes = 0;
    // Counted in both modes (counting changes nothing): go-backs, and acknowledgements that passed snd_nxt
    // (after a go-back the receiver may confirm more than was sent since; as received, snd_nxt then stays
    // below snd_una, GetOnTheFly wraps and the window looks full for good).
    uint64_t m_goBacks = 0;
    uint64_t m_ackPastNext = 0;

    uint16_t m_pg;
    uint16_t m_ipid;
    uint32_t m_win;      // bound of on-the-fly packets
    uint64_t m_baseRtt;  // base RTT of this qp
    DataRate m_max_rate; // max rate
    bool m_var_win;      // variable window size
    Time m_nextAvail;    //< Soonest time of next send
    uint32_t wp;         // current window of packets
    uint32_t lastPktSize;
    Callback<void> m_notifyAppFinish;
    Callback<void> m_notifyAppSent;
    /******************************
     * runtime states
     *****************************/
    uint32_t nvls_enable;
    DataRate m_rate; //< Current rate

    struct
    {
        DataRate m_targetRate; //< Target rate
        EventId m_eventUpdateAlpha;
        double m_alpha;
        bool m_alpha_cnp_arrived; // indicate if CNP arrived in the last slot
        bool m_first_cnp;         // indicate if the current CNP is the first CNP
        EventId m_eventDecreaseRate;
        bool m_decrease_cnp_arrived; // indicate if CNP arrived in the last slot
        uint32_t m_rpTimeStage;
        EventId m_rpTimer;
    } mlx;

    struct
    {
        uint64_t m_lastUpdateSeq;
        DataRate m_curRate;
        IntHop hop[IntHeader::maxHop];
        uint32_t keep[IntHeader::maxHop];
        uint32_t m_incStage;
        double m_lastGap;
        double u;

        struct
        {
            double u;
            DataRate Rc;
            uint32_t incStage;
        } hopState[IntHeader::maxHop];
    } hp;

    struct
    {
        uint64_t m_lastUpdateSeq;
        DataRate m_curRate;
        uint32_t m_incStage;
        uint64_t lastRtt;
        double rttDiff;
    } tmly;

    struct
    {
        uint64_t m_lastUpdateSeq;
        uint32_t m_caState;
        uint64_t m_highSeq; // when to exit cwr
        double m_alpha;
        uint32_t m_ecnCnt;
        uint32_t m_batchSizeOfAlpha;
    } dctcp;

    struct
    {
        uint64_t m_lastUpdateSeq;
        DataRate m_curRate;
        uint32_t m_incStage;
    } hpccPint;

    /***********
     * methods
     **********/
    static TypeId GetTypeId(void);
    RdmaQueuePair(uint16_t pg,
                  Ipv4Address _sip,
                  Ipv4Address _dip,
                  uint16_t _sport,
                  uint16_t _dport);
    void SetSize(uint64_t size);
    void SetWin(uint32_t win);
    void SetBaseRtt(uint64_t baseRtt);
    void SetVarWin(bool v);
    void SetAppNotifyCallback(Callback<void> notifyAppFinish);
    void SetAppSentCallback(Callback<void> notifyAppSent);

    uint64_t GetBytesLeft();
    uint64_t GetInitialSize();
    uint32_t GetSrc();
    uint32_t GetDest();
    uint64_t GetTag();
    void SetTag(uint64_t tag);
    void SetSrc(uint32_t src);
    void SetDest(uint32_t dest);
    void SetInitialSize(uint64_t size);
    uint32_t GetHash(void);
    void Acknowledge(uint64_t ack);
    uint64_t GetOnTheFly();
    bool IsWinBound();
    uint64_t GetWin(); // window size calculated from m_rate
    bool IsFinished();
    uint64_t HpGetCurWin(); // window size calculated from hp.m_curRate, used by HPCC
};

class RdmaRxQueuePair : public Object
{ // Rx side queue pair
  public:
    struct ECNAccount
    {
        uint16_t qIndex;
        uint8_t ecnbits;
        uint16_t qfb;
        uint16_t total;

        ECNAccount()
        {
            memset(this, 0, sizeof(ECNAccount));
        }
    };

    ECNAccount m_ecn_source;
    uint32_t sip, dip;
    uint16_t sport, dport;
    uint16_t m_ipid;
    uint64_t ReceiverNextExpectedSeq;
    Time m_nackTimer;
    int32_t m_milestone_rx;
    uint32_t m_lastNACK;
    EventId QcnTimerEvent; // if destroy this rxQp, remember to cancel this timer

    // Falcon-style per-packet receive timeout (see RdmaHw::ArmReceiveTimeout/
    // ReceiveTimeoutFired): (re)armed on every packet arrival for this flow,
    // regardless of routing scheme. Fires a proactive NACK if m_rto_ns
    // passes with nothing further arriving -- the only way to recover a
    // mid-stream stall with no later data to reveal it, or tail loss (no
    // later data ever existing at all), since the ordinary event-driven NACK
    // in ReceiveUdp can only ever fire in reaction to something new arriving.
    EventId m_recvTimeoutEvent;

    // Reorder-tolerant receive mode (gated by RdmaHw::m_reorderEnabled;
    // unused, and so zero-cost at runtime, when it's off). Holds
    // out-of-order segments (seq -> size) that arrived ahead of
    // ReceiverNextExpectedSeq, pending the gap being filled; drained
    // contiguously in RdmaHw::ReceiverCheckSeq.
    std::map<uint64_t, uint32_t> m_reorderBuf;
    // Our gap timer (RdmaHw attribute LossFix): when each held segment arrived (seq -> time), the in-order
    // point the current gap belongs to, since when it has been evident, and the report event.
    std::map<uint64_t, Time> m_reorderArr;
    uint64_t m_gapAt = UINT64_MAX;
    Time m_gapSince;
    EventId m_gapEvent;
    uint64_t m_maxGapAgeNs = 0; // the longest a gap stayed open (from its first evidence to its closing)
    int64_t m_lastNoticeNs = INT64_MIN / 2; // when this flow's receiver last sent a notice (either kind)
    uint64_t m_maxReorderDepthPkts; // worst-case (seq-expected) observed, in packets
    // The largest gap seen, in packets: (seq - expected) of a packet that
    // arrived ahead of the next expected byte, rounded up to whole packets,
    // counted whatever the reorder buffer is (also beyond what it can hold,
    // also with it off). Bookkeeping only, never read by the protocol; a
    // driver may reset it (scratch/longcable/ counts it over its window).
    uint64_t m_maxGapPkts;

    // Receiver-side data-delivery completion (RdmaHw::RegisterExpectedRx /
    // m_rxDataCompleteCallback): the sender-side QpComplete only fires once
    // the LAST byte's ACK has round-tripped back, which taxes every flow's
    // measured FCT with one full RTT purely for that confirmation -- a cost
    // that exists even with zero contention and is not a routing problem.
    // m_expectedTotalSize (set once, at flow-schedule time, by the driver,
    // which is the only thing that actually knows a flow's size up front)
    // lets ReceiveUdp detect the strictly-earlier moment the data itself is
    // fully and contiguously delivered, without waiting for that return trip.
    uint64_t m_expectedTotalSize; // 0 = not registered / unknown
    bool m_dataDeliveryDone;      // true once the completion callback has fired (fire-once)

    static TypeId GetTypeId(void);
    RdmaRxQueuePair();
    uint32_t GetHash(void);
};

class RdmaQueuePairGroup : public Object
{
  public:
    std::vector<Ptr<RdmaQueuePair>> m_qps;
    // std::vector<Ptr<RdmaRxQueuePair> > m_rxQps;

    static TypeId GetTypeId(void);
    RdmaQueuePairGroup(void);
    uint32_t GetN(void);
    Ptr<RdmaQueuePair> Get(uint32_t idx);
    Ptr<RdmaQueuePair> operator[](uint32_t idx);
    void AddQp(Ptr<RdmaQueuePair> qp);
    // void AddRxQp(Ptr<RdmaRxQueuePair> rxQp);
    void Clear(void);
};

} // namespace ns3

#endif /* RDMA_QUEUE_PAIR_H */
