#ifndef RDMA_HW_H
#define RDMA_HW_H

#include "pint.h"
#include "qbb-net-device.h"

#include <ns3/custom-header.h>
#include <ns3/node.h>
#include <ns3/rdma-queue-pair.h>
#include <ns3/rdma.h>

#include <set>
#include <unordered_map>

namespace ns3
{

struct RdmaInterfaceMgr
{
    // The QbbDevice dev contains many qps in qpGrp
    Ptr<QbbNetDevice> dev;
    Ptr<RdmaQueuePairGroup> qpGrp;

    RdmaInterfaceMgr()
        : dev(NULL),
          qpGrp(NULL)
    {
    }

    RdmaInterfaceMgr(Ptr<QbbNetDevice> _dev)
    {
        dev = _dev;
    }
};

class RdmaHw : public Object
{
  public:
    // L2 retransmission strategy, selected via the "RetransmitMode" attribute:
    //  - RTX_GO_BACK_N: a NACK rewinds snd_nxt to snd_una and everything
    //    from there is resent, in order, from scratch -- no SACK bitmap, no
    //    receiver timeout, matching this simulator's original behavior.
    //  - RTX_SELECTIVE_REPEAT: Falcon-style selective retransmission -- a
    //    SACK bitmap tracks exactly which outstanding segments the receiver
    //    already has, a NACK retransmits only the confirmed-missing one, and
    //    a per-flow receiver-side timeout proactively NACKs a stalled flow
    //    instead of waiting for a later arrival to reveal the gap.
    enum RetransmitMode
    {
        RTX_GO_BACK_N = 0,
        RTX_SELECTIVE_REPEAT = 1,
    };

    static TypeId GetTypeId(void);
    RdmaHw();

    Ptr<Node> m_node;
    DataRate m_minRate; //< Min sending rate
    uint32_t m_mtu;
    uint32_t m_cc_mode;
    double m_nack_interval;
    uint32_t m_chunk;
    uint32_t m_ack_interval;
    uint32_t m_rtxMode; // one of RetransmitMode, see above
    bool m_backto0;
    bool m_var_win, m_fast_react;
    bool m_rateBound;
    uint32_t m_total_pause_times;
    uint32_t m_paused_times;
    std::vector<RdmaInterfaceMgr> m_nic; // list of running nic controlled by this RdmaHw
    std::unordered_map<uint64_t, Ptr<RdmaQueuePair>> m_qpMap;     // mapping from uint64_t to qp
    std::unordered_map<uint64_t, Ptr<RdmaRxQueuePair>> m_rxQpMap; // mapping from uint64_t to rx qp
    std::unordered_map<uint32_t, std::vector<int>>
        m_rtTable; // map from ip address (u32) to possible ECMP port (index of dev)
    std::unordered_map<uint32_t, std::vector<int>>
        m_rtTable_nxthop_nvswitch; // map from ip address (u32) to possible ECMP port (index of dev)
                                   // connected to nvswitch
    uint32_t m_gpus_per_server;    // uesed for routing; if src and dst in the same server, then
                                   // communicate by nvswitch.
    uint32_t nvls_enable;
    std::set<uint32_t> nvswitch_set;

    // qp complete callback
    typedef Callback<void, Ptr<RdmaQueuePair>> QpCompleteCallback;
    QpCompleteCallback m_qpCompleteCallback;
    typedef Callback<void, Ptr<RdmaQueuePair>> SendCompleteCallback;
    SendCompleteCallback m_sendCompleteCallback;

    // Receiver-side data-delivery-complete callback -- see
    // RdmaQueuePair.h's m_expectedTotalSize comment for why this exists
    // alongside (not instead of) QpCompleteCallback: that one still drives
    // all the real sender-side protocol bookkeeping (qp cleanup, RTO
    // cancellation); this one exists purely so a driver can measure FCT
    // without the trailing final-ACK round trip baked in. Fired with
    // (sip, dip, sport, dport) in the flow's natural orientation (sender's
    // ip/port, then receiver's), matching how flows are identified
    // everywhere else (fct.csv, AddQueuePair's own argument order).
    typedef Callback<void, uint32_t, uint32_t, uint16_t, uint16_t> RxDataCompleteCallback;
    RxDataCompleteCallback m_rxDataCompleteCallback;
    void SetRxDataCompleteCallback(RxDataCompleteCallback cb);
    // Called once per rx flow, at flow-schedule time, by the driver (the
    // only thing that knows a flow's total size up front) on the
    // DESTINATION host's RdmaHw. ownIp/ownPort are this host's own
    // ip/port for the flow (what GetRxQp calls "sip"/"sport" -- see its
    // call site in ReceiveUdp); remoteIp/remotePort are the sender's.
    void RegisterExpectedRx(uint32_t ownIp,
                             uint32_t remoteIp,
                             uint16_t ownPort,
                             uint16_t remotePort,
                             uint16_t pg,
                             uint64_t totalSize);

    // for monitor
    std::vector<uint64_t> tx_bytes;                // <port_id, tx_bytes>
    std::unordered_map<uint64_t, uint32_t> qp_cnp; // key of qp ---> received cnp number
    std::vector<uint64_t> last_tx_bytes;           // last sampling value <port_id, tx_bytes>
    std::unordered_map<uint64_t, uint32_t>
        last_qp_cnp; // last sampling value key of qp ---> received cnp number
    std::unordered_map<uint64_t, uint64_t>
        last_qp_rate; // last sampling value key of qp ---> sending rate
    void UpdateTxBytes(uint32_t port_id, uint64_t bytes);
    void PrintHostBW(FILE* bw_output, uint32_t bw_mon_interval);
    void PrintQPRate(FILE* rate_output);
    void PrintQPCnpNumber(FILE* cnp_output);

    // nvls
    void enable_nvls();
    void disable_nvls();
    void add_nvswitch(uint32_t nvswitch_id);

    void SetNode(Ptr<Node> node);
    void Setup(
        QpCompleteCallback cb,
        SendCompleteCallback send_cb); // setup shared data and callbacks with the QbbNetDevice
    static uint64_t GetQpKey(uint32_t dip,
                             uint16_t sport,
                             uint16_t pg); // get the lookup key for m_qpMap
    Ptr<RdmaQueuePair> GetQp(uint32_t dip, uint16_t sport, uint16_t pg); // get the qp
    uint32_t GetNicIdxOfQp(Ptr<RdmaQueuePair> qp); // get the NIC index of the qp
    void AddQueuePair(uint32_t src,
                      uint32_t dest,
                      uint64_t tag,
                      uint64_t size,
                      uint16_t pg,
                      Ipv4Address _sip,
                      Ipv4Address _dip,
                      uint16_t _sport,
                      uint16_t _dport,
                      uint32_t win,
                      uint64_t baseRtt,
                      Callback<void> notifyAppFinish,
                      Callback<void> notifyAppSent); // add a new qp (new send)
    void DeleteQueuePair(Ptr<RdmaQueuePair> qp);

    Ptr<RdmaRxQueuePair> GetRxQp(uint32_t sip,
                                 uint32_t dip,
                                 uint16_t sport,
                                 uint16_t dport,
                                 uint16_t pg,
                                 bool create);        // get a rxQp
    uint32_t GetNicIdxOfRxQp(Ptr<RdmaRxQueuePair> q); // get the NIC index of the rxQp
    void DeleteRxQp(uint32_t dip, uint16_t pg, uint16_t dport);

    int ReceiveUdp(Ptr<Packet> p, CustomHeader& ch);
    int ReceiveCnp(Ptr<Packet> p, CustomHeader& ch);
    int ReceiveAck(Ptr<Packet> p, CustomHeader& ch); // handle both ACK and NACK
    int Receive(Ptr<Packet> p,
                CustomHeader&
                    ch); // callback function that the QbbNetDevice should use when receive packets.
                         // Only NIC can call this function. And do not call this upon PFC

    void PCIePause(uint32_t nic_idx, uint32_t qIndex);
    void PCIeResume(uint32_t nic_idx, uint32_t qIndex);
    void EnablePause();
    bool enable_pcie_pause;

    void CheckandSendQCN(Ptr<RdmaRxQueuePair> q);
    int ReceiverCheckSeq(uint64_t seq, Ptr<RdmaRxQueuePair> q, uint32_t size);

    // Reorder-tolerant receive mode (off by default: DOR's pinned paths never
    // reorder, so there's never anything to buffer). When enabled,
    // out-of-order arrivals within ReorderBufferPackets*Mtu of
    // ReceiverNextExpectedSeq are buffered (and reported via the SACK bitmap)
    // instead of being dropped; only a gap wider than that -- a real loss,
    // not routing-induced skew -- goes unbuffered, though it's still
    // reported the same way (a NACK carrying whatever else is buffered).
    bool m_reorderEnabled;
    uint32_t m_reorderBufferPackets;
    uint64_t GetMaxReorderDepthPkts() const; // max over all rx queue pairs on this host
    void AddHeader(Ptr<Packet> p, uint16_t protocolNumber);
    static uint16_t EtherToPpp(uint16_t protocol);

    // RTX_GO_BACK_N: a NACK means "everything from snd_una onward is
    // presumed lost"; just rewind snd_nxt and let GetNxtPacket resend from
    // there as if it were new data.
    void RecoverQueue(Ptr<RdmaQueuePair> qp);

    // RTX_SELECTIVE_REPEAT (Falcon-style). ProcessSack folds a received
    // ACK/NACK's cumulative-ack + SACK bitmap into qp's state and queues any
    // range the bitmap proves is a real hole (unsacked, with later data
    // already sacked past it); QueueForRetransmit is the shared
    // enqueue-if-not-already-pending helper.
    void ProcessSack(Ptr<RdmaQueuePair> qp,
                      uint64_t cumAck,
                      uint64_t sackBitmap,
                      bool confirmedLoss);
    void QueueForRetransmit(Ptr<RdmaQueuePair> qp, uint64_t seq, uint32_t size);
    void QpComplete(Ptr<RdmaQueuePair> qp);
    void SetLinkDown(Ptr<QbbNetDevice> dev);

    // Shared ACK/NACK packet builder -- used both by the ordinary
    // event-driven path in ReceiveUdp (triggered by a just-arrived data
    // packet) and by the Falcon-style per-packet receive timeout below
    // (triggered by the *absence* of one, so there's no CustomHeader to
    // pull ih/ecn/tos from -- callers outside ReceiveUdp just pass
    // IntHeader()/false/0, which is fine since cc_mode=0, this project's
    // only use of the timeout path, never consumes INT telemetry anyway).
    void SendAckOrNack(Ptr<RdmaRxQueuePair> rxQp,
                        bool isNack,
                        const IntHeader& ih,
                        bool ecn,
                        uint8_t tos);

    // Falcon-style per-packet receive timeout. ReceiveUdp (re)arms this on
    // every arrival for a flow, in-order or not; if m_rto_ns passes with
    // nothing further arriving, ReceiveTimeoutFired proactively sends a NACK
    // for whatever's still missing. This is what actually breaks both a
    // mid-stream stall (the segment that would reveal the gap via a new
    // out-of-order arrival never comes) and tail loss (there's no "later"
    // data to reveal a gap at all) -- the ordinary event-driven NACK in
    // ReceiveUdp can only ever fire in response to something new arriving,
    // which by definition can't happen in either of those cases. The actual
    // retransmission then happens exactly as it would for any other NACK,
    // via ProcessSack's confirmed-loss path on the sender.
    void ArmReceiveTimeout(Ptr<RdmaRxQueuePair> rxQp);
    void ReceiveTimeoutFired(Ptr<RdmaRxQueuePair> rxQp);
    double m_rto_ns;

    // --- Our loss-recovery fixes (scratch/longcable/, faults A and B; off = as received) ---
    // A: a sender resend timer; a receiver gap timer (a gap older than m_lossThresholdNs is reported,
    // repeated no sooner than m_nack_interval); a go-back-N sender ignores stale reports.
    // B: a report names the whole first gap and the sender resends it at once; optionally
    // (m_holdSender) a selective-repeat sender never has more in flight than the receiver's buffer.
    bool m_lossFix;
    double m_senderRtoNs;
    double m_lossThresholdNs;
    bool m_holdSender;
    uint64_t m_cntGapReports = 0;     // reports sent by the gap timer
    uint64_t m_cntSenderTimeouts = 0; // resends started by the sender timer
    uint64_t m_cntStaleIgnored = 0;   // reports a sender ignored as stale
    // how long gaps stayed open, from first evidence to closing (ms): <5, 5-10, 10-12, 12-15, 15-20, 20-30, 30-60, >=60
    uint64_t m_gapAgeHist[8] = {0, 0, 0, 0, 0, 0, 0, 0};
    // Our notice of its own (2026-12-03, plans/2026-12-03-plan-c.md): with m_ownNotice and DCQCN, a marked data packet
    // that sends nothing back (held in the reorder buffer, a duplicate, or a loss report held back by the
    // interval) still sends the sender a congestion notice, as a packet of its own (protocol 0xFF) that only
    // DCQCN reads, unless the flow had a notice of either kind within m_ownNoticeGapNs. Off: as received
    // (a notice travels only on the acknowledgement a packet triggers).
    bool m_ownNotice;
    uint64_t m_ownNoticeGapNs;
    uint64_t m_cntSilentMarks = 0;   // marked data packets that sent nothing back (counted with m_ownNotice)
    uint64_t m_cntOwnNotices = 0;    // notices of their own sent
    uint64_t m_cntOwnNoticesIn = 0;  // notices of their own received (as a sender)
    void SendOwnNotice(Ptr<RdmaRxQueuePair> rxQp);
    void ArmSenderTimer(Ptr<RdmaQueuePair> qp, bool restart);
    void SenderTimerFired(Ptr<RdmaQueuePair> qp);
    void UpdateGapTimer(Ptr<RdmaRxQueuePair> rxQp);
    void GapTimerFired(Ptr<RdmaRxQueuePair> rxQp);
    void ResendGap(Ptr<RdmaQueuePair> qp, uint64_t from, uint64_t to);

    int SendPacketComplete(Ptr<Packet> p, CustomHeader& ch);
    void SendComplete(Ptr<RdmaQueuePair> qp);

    // call this function after the NIC is setup
    void AddTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx, bool is_nvswitch);
    void ClearTable();
    void RedistributeQp();

    Ptr<Packet> BuildDataPacket(Ptr<RdmaQueuePair> qp, uint64_t seq, uint32_t payload_size);
    Ptr<Packet> GetNxtPacket(Ptr<RdmaQueuePair> qp); // get next packet to send, inc snd_nxt
    void PktSent(Ptr<RdmaQueuePair> qp, Ptr<Packet> pkt, Time interframeGap);
    void UpdateNextAvail(Ptr<RdmaQueuePair> qp, Time interframeGap, uint32_t pkt_size);
    void ChangeRate(Ptr<RdmaQueuePair> qp, DataRate new_rate);
    /******************************
     * Mellanox's version of DCQCN
     *****************************/
    double m_g;              // feedback weight
    double m_rateOnFirstCNP; // the fraction of line rate to set on first CNP
    bool m_EcnClampTgtRate;
    double m_rpgTimeReset;
    double m_rateDecreaseInterval;
    uint32_t m_rpgThreshold;
    double m_alpha_resume_interval;
    DataRate m_rai;  //< Rate of additive increase
    DataRate m_rhai; //< Rate of hyper-additive increase

    // the Mellanox's version of alpha update:
    // every fixed time slot, update alpha.
    void UpdateAlphaMlx(Ptr<RdmaQueuePair> q);
    void ScheduleUpdateAlphaMlx(Ptr<RdmaQueuePair> q);

    // Mellanox's version of CNP receive
    void cnp_received_mlx(Ptr<RdmaQueuePair> q);

    // Mellanox's version of rate decrease
    // It checks every m_rateDecreaseInterval if CNP arrived (m_decrease_cnp_arrived).
    // If so, decrease rate, and reset all rate increase related things
    void CheckRateDecreaseMlx(Ptr<RdmaQueuePair> q);
    void ScheduleDecreaseRateMlx(Ptr<RdmaQueuePair> q, uint32_t delta);

    // Mellanox's version of rate increase
    void RateIncEventTimerMlx(Ptr<RdmaQueuePair> q);
    void RateIncEventMlx(Ptr<RdmaQueuePair> q);
    void FastRecoveryMlx(Ptr<RdmaQueuePair> q);
    void ActiveIncreaseMlx(Ptr<RdmaQueuePair> q);
    void HyperIncreaseMlx(Ptr<RdmaQueuePair> q);

    /***********************
     * High Precision CC
     ***********************/
    double m_targetUtil;
    double m_utilHigh;
    uint32_t m_miThresh;
    bool m_multipleRate;
    bool m_sampleFeedback; // only react to feedback every RTT, or qlen > 0
    void HandleAckHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);
    void UpdateRateHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool fast_react);
    void UpdateRateHpTest(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool fast_react);
    void FastReactHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);

    /**********************
     * TIMELY
     *********************/
    double m_tmly_alpha, m_tmly_beta;
    uint64_t m_tmly_TLow, m_tmly_THigh, m_tmly_minRtt;
    void HandleAckTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);
    void UpdateRateTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool us);
    void FastReactTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);

    /**********************
     * DCTCP
     *********************/
    DataRate m_dctcp_rai;
    void HandleAckDctcp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);

    /*********************
     * HPCC-PINT
     ********************/
    uint32_t pint_smpl_thresh;
    void SetPintSmplThresh(double p);
    void HandleAckHpPint(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch);
    void UpdateRateHpPint(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool fast_react);
};

} /* namespace ns3 */

#endif /* RDMA_HW_H */
