#include "rdma-hw.h"

#include "cn-header.h"
#include "ppp-header.h"
#include "qbb-header.h"

#include "ns3/boolean.h"
#include "ns3/data-rate.h"
#include "ns3/double.h"
#include "ns3/pointer.h"
#include "ns3/ppp-header.h"
#include "ns3/uinteger.h"
#include <ns3/ipv4-header.h>
#include <ns3/simple-seq-ts-header.h>
#include <ns3/simulator.h>
#include <ns3/udp-header.h>
#ifdef NS3_MTP
#include "ns3/mtp-interface.h"
#endif
#include <iostream> // debug

namespace ns3
{

TypeId
RdmaHw::GetTypeId(void)
{
    static TypeId tid =
        TypeId("ns3::RdmaHw")
            .SetParent<Object>()
            .AddAttribute("MinRate",
                          "Minimum rate of a throttled flow",
                          DataRateValue(DataRate("100Mb/s")),
                          MakeDataRateAccessor(&RdmaHw::m_minRate),
                          MakeDataRateChecker())
            .AddAttribute("Mtu",
                          "Mtu.",
                          UintegerValue(1000),
                          MakeUintegerAccessor(&RdmaHw::m_mtu),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("CcMode",
                          "which mode of DCQCN is running",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::m_cc_mode),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("NACKGenerationInterval",
                          "The NACK Generation interval",
                          DoubleValue(500.0),
                          MakeDoubleAccessor(&RdmaHw::m_nack_interval),
                          MakeDoubleChecker<double>())
            .AddAttribute("RetransmitMode",
                          "L2 retransmission strategy: RdmaHw::RTX_GO_BACK_N (0, this "
                          "simulator's original behavior -- a NACK rewinds snd_nxt to snd_una "
                          "and everything from there is resent from scratch) or "
                          "RdmaHw::RTX_SELECTIVE_REPEAT (1, default -- Falcon-style: a SACK "
                          "bitmap + per-packet receiver timeout let only the confirmed-missing "
                          "segment(s) be retransmitted). See the RetransmitMode enum's comment "
                          "on RdmaHw for the full tradeoff.",
                          UintegerValue(RdmaHw::RTX_SELECTIVE_REPEAT),
                          MakeUintegerAccessor(&RdmaHw::m_rtxMode),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("RtoNs",
                          "Falcon-style per-packet receive timeout (ns), at the RECEIVER: how "
                          "long a flow may go with no packet arriving at all before "
                          "RdmaHw::ReceiveTimeoutFired proactively sends a NACK for whatever's "
                          "still missing, instead of waiting for a new arrival to reveal the "
                          "gap (which may never come -- e.g. the sender already sent "
                          "everything it has, or the lost segment was the very last one, so "
                          "there's no 'later' data to reveal a hole via SACK at all). Ordinary "
                          "event-driven NACKs (ReceiveUdp, triggered by something actually "
                          "arriving) are unaffected and remain the fast path. Only used when "
                          "RetransmitMode is RTX_SELECTIVE_REPEAT.",
                          DoubleValue(2000000.0),
                          MakeDoubleAccessor(&RdmaHw::m_rto_ns),
                          MakeDoubleChecker<double>())
            .AddAttribute("L2ChunkSize",
                          "Layer 2 chunk size. Disable chunk mode if equals to 0.",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::m_chunk),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("L2AckInterval",
                          "Layer 2 Ack intervals. Disable ack if equals to 0.",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::m_ack_interval),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("L2BackToZero",
                          "Layer 2 go back to zero transmission.",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_backto0),
                          MakeBooleanChecker())
            .AddAttribute("EwmaGain",
                          "Control gain parameter which determines the level of rate decrease",
                          DoubleValue(1.0 / 16),
                          MakeDoubleAccessor(&RdmaHw::m_g),
                          MakeDoubleChecker<double>())
            .AddAttribute("RateOnFirstCnp",
                          "the fraction of rate on first CNP",
                          DoubleValue(1.0),
                          MakeDoubleAccessor(&RdmaHw::m_rateOnFirstCNP),
                          MakeDoubleChecker<double>())
            .AddAttribute("ClampTargetRate",
                          "Clamp target rate.",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_EcnClampTgtRate),
                          MakeBooleanChecker())
            .AddAttribute("RPTimer",
                          "The rate increase timer at RP in microseconds",
                          DoubleValue(1500.0),
                          MakeDoubleAccessor(&RdmaHw::m_rpgTimeReset),
                          MakeDoubleChecker<double>())
            .AddAttribute("RateDecreaseInterval",
                          "The interval of rate decrease check",
                          DoubleValue(4.0),
                          MakeDoubleAccessor(&RdmaHw::m_rateDecreaseInterval),
                          MakeDoubleChecker<double>())
            .AddAttribute("FastRecoveryTimes",
                          "The rate increase timer at RP",
                          UintegerValue(5),
                          MakeUintegerAccessor(&RdmaHw::m_rpgThreshold),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("AlphaResumInterval",
                          "The interval of resuming alpha",
                          DoubleValue(55.0),
                          MakeDoubleAccessor(&RdmaHw::m_alpha_resume_interval),
                          MakeDoubleChecker<double>())
            .AddAttribute("RateAI",
                          "Rate increment unit in AI period",
                          DataRateValue(DataRate("5Mb/s")),
                          MakeDataRateAccessor(&RdmaHw::m_rai),
                          MakeDataRateChecker())
            .AddAttribute("RateHAI",
                          "Rate increment unit in hyperactive AI period",
                          DataRateValue(DataRate("50Mb/s")),
                          MakeDataRateAccessor(&RdmaHw::m_rhai),
                          MakeDataRateChecker())
            .AddAttribute("VarWin",
                          "Use variable window size or not",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_var_win),
                          MakeBooleanChecker())
            .AddAttribute("FastReact",
                          "Fast React to congestion feedback",
                          BooleanValue(true),
                          MakeBooleanAccessor(&RdmaHw::m_fast_react),
                          MakeBooleanChecker())
            .AddAttribute("MiThresh",
                          "Threshold of number of consecutive AI before MI",
                          UintegerValue(5),
                          MakeUintegerAccessor(&RdmaHw::m_miThresh),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("TargetUtil",
                          "The Target Utilization of the bottleneck bandwidth, by default 95%",
                          DoubleValue(0.95),
                          MakeDoubleAccessor(&RdmaHw::m_targetUtil),
                          MakeDoubleChecker<double>())
            .AddAttribute(
                "UtilHigh",
                "The upper bound of Target Utilization of the bottleneck bandwidth, by default 98%",
                DoubleValue(0.98),
                MakeDoubleAccessor(&RdmaHw::m_utilHigh),
                MakeDoubleChecker<double>())
            .AddAttribute("RateBound",
                          "Bound packet sending by rate, for test only",
                          BooleanValue(true),
                          MakeBooleanAccessor(&RdmaHw::m_rateBound),
                          MakeBooleanChecker())
            .AddAttribute("MultiRate",
                          "Maintain multiple rates in HPCC",
                          BooleanValue(true),
                          MakeBooleanAccessor(&RdmaHw::m_multipleRate),
                          MakeBooleanChecker())
            .AddAttribute("SampleFeedback",
                          "Whether sample feedback or not",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_sampleFeedback),
                          MakeBooleanChecker())
            .AddAttribute("TimelyAlpha",
                          "Alpha of TIMELY",
                          DoubleValue(0.875),
                          MakeDoubleAccessor(&RdmaHw::m_tmly_alpha),
                          MakeDoubleChecker<double>())
            .AddAttribute("TimelyBeta",
                          "Beta of TIMELY",
                          DoubleValue(0.8),
                          MakeDoubleAccessor(&RdmaHw::m_tmly_beta),
                          MakeDoubleChecker<double>())
            .AddAttribute("TimelyTLow",
                          "TLow of TIMELY (ns)",
                          UintegerValue(50000),
                          MakeUintegerAccessor(&RdmaHw::m_tmly_TLow),
                          MakeUintegerChecker<uint64_t>())
            .AddAttribute("TimelyTHigh",
                          "THigh of TIMELY (ns)",
                          UintegerValue(500000),
                          MakeUintegerAccessor(&RdmaHw::m_tmly_THigh),
                          MakeUintegerChecker<uint64_t>())
            .AddAttribute("TimelyMinRtt",
                          "MinRtt of TIMELY (ns)",
                          UintegerValue(20000),
                          MakeUintegerAccessor(&RdmaHw::m_tmly_minRtt),
                          MakeUintegerChecker<uint64_t>())
            .AddAttribute("DctcpRateAI",
                          "DCTCP's Rate increment unit in AI period",
                          DataRateValue(DataRate("1000Mb/s")),
                          MakeDataRateAccessor(&RdmaHw::m_dctcp_rai),
                          MakeDataRateChecker())
            .AddAttribute("PintSmplThresh",
                          "PINT's sampling threshold in rand()%65536",
                          UintegerValue(65536),
                          MakeUintegerAccessor(&RdmaHw::pint_smpl_thresh),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("GPUsPerServer",
                          "the number of gpus in a server, used for routing",
                          UintegerValue(1),
                          MakeUintegerAccessor(&RdmaHw::m_gpus_per_server),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("TotalPauseTimes",
                          "The number of pause times to simulate PFC pause due to PCIe",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::m_total_pause_times),
                          MakeUintegerChecker<uint64_t>())
            .AddAttribute("NVLS_enable",
                          "NVLS enable info",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::nvls_enable),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("ReorderEnabled",
                          "Accept out-of-order arrivals into a bounded reorder buffer instead of "
                          "NACKing them (needed for packet-sprayed/adaptively-routed traffic; "
                          "DOR doesn't need this, its paths are pinned per-flow)",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_reorderEnabled),
                          MakeBooleanChecker())
            .AddAttribute("ReorderBufferPackets",
                          "Reorder buffer size in MTU-sized packets; arrivals further ahead of "
                          "ReceiverNextExpectedSeq than this still NACK as a real loss",
                          UintegerValue(0),
                          MakeUintegerAccessor(&RdmaHw::m_reorderBufferPackets),
                          MakeUintegerChecker<uint32_t>())
            .AddAttribute("LossFix",
                          "Our loss-recovery fixes (scratch/longcable/, faults A and B): a sender "
                          "resend timer, a receiver gap timer, stale reports ignored, whole gaps "
                          "resent, and optionally the selective-repeat sender held to the "
                          "receiver's buffer. false = as received.",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_lossFix),
                          MakeBooleanChecker())
            .AddAttribute("SenderRtoNs",
                          "With LossFix: the sender's resend timer (ns); 4.096 us x 2^14 by default",
                          DoubleValue(67108864.0),
                          MakeDoubleAccessor(&RdmaHw::m_senderRtoNs),
                          MakeDoubleChecker<double>())
            .AddAttribute("LossThresholdNs",
                          "With LossFix: a gap older than this is reported (ns); a sender does not "
                          "resend a segment it sent less than this ago",
                          DoubleValue(20000000.0),
                          MakeDoubleAccessor(&RdmaHw::m_lossThresholdNs),
                          MakeDoubleChecker<double>())
            .AddAttribute("OwnNotice",
                          "With DCQCN: a marked data packet that sends nothing back still sends the "
                          "sender a congestion notice of its own (at most one per OwnNoticeGapNs a flow)",
                          BooleanValue(false),
                          MakeBooleanAccessor(&RdmaHw::m_ownNotice),
                          MakeBooleanChecker())
            .AddAttribute("OwnNoticeGapNs",
                          "The least time between two notices to one flow for a notice of its own (ns)",
                          UintegerValue(50000),
                          MakeUintegerAccessor(&RdmaHw::m_ownNoticeGapNs),
                          MakeUintegerChecker<uint64_t>())
            .AddAttribute("HoldSender",
                          "With LossFix, selective repeat, a reorder buffer above 0: never more in "
                          "flight than the receiver's reorder buffer holds",
                          BooleanValue(true),
                          MakeBooleanAccessor(&RdmaHw::m_holdSender),
                          MakeBooleanChecker());
    return tid;
}

RdmaHw::RdmaHw()
{
}

uint64_t
RdmaHw::GetMaxReorderDepthPkts() const
{
    uint64_t best = 0;
    for (auto& kv : m_rxQpMap)
        if (kv.second->m_maxReorderDepthPkts > best)
            best = kv.second->m_maxReorderDepthPkts;
    return best;
}

void
RdmaHw::enable_nvls()
{
    nvls_enable = 1;
}

void
RdmaHw::disable_nvls()
{
    nvls_enable = 0;
}

void
RdmaHw::add_nvswitch(uint32_t nvswitch_id)
{
    nvswitch_set.insert(nvswitch_id);
}

void
RdmaHw::SetNode(Ptr<Node> node)
{
    m_node = node;
}

void
RdmaHw::SetRxDataCompleteCallback(RxDataCompleteCallback cb)
{
    m_rxDataCompleteCallback = cb;
}

void
RdmaHw::RegisterExpectedRx(uint32_t ownIp,
                           uint32_t remoteIp,
                           uint16_t ownPort,
                           uint16_t remotePort,
                           uint16_t pg,
                           uint64_t totalSize)
{
    Ptr<RdmaRxQueuePair> q = GetRxQp(ownIp, remoteIp, ownPort, remotePort, pg, true);
    q->m_expectedTotalSize = totalSize;
}

void
RdmaHw::Setup(QpCompleteCallback cb, SendCompleteCallback send_cb)
{
    tx_bytes.resize(m_nic.size());
    last_tx_bytes.resize(m_nic.size());
    for (uint32_t i = 0; i < m_nic.size(); i++)
    {
        tx_bytes[i] = 0;
        last_tx_bytes[i] = 0;
        Ptr<QbbNetDevice> dev = m_nic[i].dev;
        if (dev == nullptr)
            continue;
        // share data with NIC
        dev->m_rdmaEQ->m_qpGrp = m_nic[i].qpGrp;
        // setup callback
        dev->m_rdmaReceiveCb = MakeCallback(&RdmaHw::Receive, this);
        dev->m_rdmaSentCb = MakeCallback(&RdmaHw::SendPacketComplete, this);
        dev->m_rdmaLinkDownCb = MakeCallback(&RdmaHw::SetLinkDown, this);
        dev->m_rdmaPktSent = MakeCallback(&RdmaHw::PktSent, this);
        dev->m_rdmaUpdateTxBytes = MakeCallback(&RdmaHw::UpdateTxBytes, this);
        // config NIC
        dev->m_rdmaEQ->m_rdmaGetNxtPkt = MakeCallback(&RdmaHw::GetNxtPacket, this);
    }
    // setup qp complete callback
    m_qpCompleteCallback = cb;
    m_sendCompleteCallback = send_cb;
}

uint32_t
ip_to_node_id(Ipv4Address ip)
{
    return (ip.Get() >> 8) & 0xffff;
}

uint32_t
RdmaHw::GetNicIdxOfQp(Ptr<RdmaQueuePair> qp)
{
    uint32_t src = qp->m_src;
    uint32_t dst = qp->m_dest;
    if (src / m_gpus_per_server == dst / m_gpus_per_server ||
        m_rtTable_nxthop_nvswitch.count(qp->dip.Get()) != 0)
    { // src and dst are in the same server, communicate through nvswitch
        auto& v = m_rtTable_nxthop_nvswitch[qp->dip.Get()];
        if (v.size() > 0)
        {
            return v[qp->GetHash() % v.size()];
        }
        else
        {
            NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
        }
    }
    else
    { // src and dst don't in the same server, communicate through swicth
        auto& v = m_rtTable[qp->dip.Get()];
        if (v.size() > 0)
        {
            return v[qp->GetHash() % v.size()];
        }
        else
        {
            NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
        }
    }
}

uint64_t
RdmaHw::GetQpKey(uint32_t dip, uint16_t sport, uint16_t pg)
{
    return ((uint64_t)dip << 32) | ((uint64_t)sport << 16) | (uint64_t)pg;
}

Ptr<RdmaQueuePair>
RdmaHw::GetQp(uint32_t dip, uint16_t sport, uint16_t pg)
{
    uint64_t key = GetQpKey(dip, sport, pg);
    auto it = m_qpMap.find(key);
    if (it != m_qpMap.end())
        return it->second;
    return nullptr;
}

void
RdmaHw::AddQueuePair(uint32_t src,
                     uint32_t dest,
                     uint64_t tag,
                     uint64_t size,
                     uint16_t pg,
                     Ipv4Address sip,
                     Ipv4Address dip,
                     uint16_t sport,
                     uint16_t dport,
                     uint32_t win,
                     uint64_t baseRtt,
                     Callback<void> notifyAppFinish,
                     Callback<void> notifyAppSent)
{
    // create qp
    Ptr<RdmaQueuePair> qp = CreateObject<RdmaQueuePair>(pg, sip, dip, sport, dport);
    qp->SetSrc(src);
    qp->SetDest(dest);
    qp->SetTag(tag);
    qp->SetSize(size);
    qp->SetInitialSize(size);
    qp->SetWin(win);
    qp->SetBaseRtt(baseRtt);
    qp->SetVarWin(m_var_win);
    // Our fix B (optional): the selective-repeat sender held to the receiver's reorder buffer
    // (above 0 only: at 0 the receiver holds nothing, so the hold would allow nothing in flight).
    if (m_lossFix && m_holdSender && m_rtxMode == RTX_SELECTIVE_REPEAT && m_reorderEnabled &&
        m_reorderBufferPackets > 0)
        qp->m_holdBytes = (uint64_t)m_reorderBufferPackets * m_mtu;
    qp->SetAppNotifyCallback(notifyAppFinish);
    qp->SetAppSentCallback(notifyAppSent);
    // add qp
    uint32_t nic_idx = GetNicIdxOfQp(qp);

    // std::cout << "src is: " << src << ", dst is: " << dest <<  ", nic_idx: " << nic_idx << ", and
    // the m_nic size is: " << m_nic.size() << std::endl; Assign the qp to specific qbbnetdevice
    m_nic[nic_idx].qpGrp->AddQp(qp);
    uint64_t key = GetQpKey(dip.Get(), sport, pg);
    m_qpMap[key] = qp;
    qp_cnp[key] = 0;
    last_qp_cnp[key] = 0;
    last_qp_rate[key] = 0;

    // set init variables
    DataRate m_bps = m_nic[nic_idx].dev->GetDataRate();
    qp->m_rate = m_bps;
    qp->m_max_rate = m_bps;
    if (m_cc_mode == 1)
    {
        qp->mlx.m_targetRate = m_bps;
    }
    else if (m_cc_mode == 3)
    {
        qp->hp.m_curRate = m_bps;
        if (m_multipleRate)
        {
            for (uint32_t i = 0; i < IntHeader::maxHop; i++)
                qp->hp.hopState[i].Rc = m_bps;
        }
    }
    else if (m_cc_mode == 7)
    {
        qp->tmly.m_curRate = m_bps;
    }
    else if (m_cc_mode == 10)
    {
        qp->hpccPint.m_curRate = m_bps;
    }
    // NVLS settings
    if (nvls_enable == 1)
        qp->nvls_enable = 1;
    else
        qp->nvls_enable = 0;
    // Notify Nic
    m_nic[nic_idx].dev->NewQp(qp);
}

void
RdmaHw::DeleteQueuePair(Ptr<RdmaQueuePair> qp)
{
    // remove qp from the m_qpMap
    uint64_t key = GetQpKey(qp->dip.Get(), qp->sport, qp->m_pg);
    m_qpMap.erase(key);
    qp_cnp.erase(key);
    last_qp_cnp.erase(key);
    last_qp_rate.erase(key);
}

Ptr<RdmaRxQueuePair>
RdmaHw::GetRxQp(uint32_t sip,
                uint32_t dip,
                uint16_t sport,
                uint16_t dport,
                uint16_t pg,
                bool create)
{
    uint64_t key = ((uint64_t)dip << 32) | ((uint64_t)pg << 16) | (uint64_t)dport;
#ifdef NS3_MTP
    {
        MtpInterface::CriticalSection cs;
#endif
        auto it = m_rxQpMap.find(key);
        if (it != m_rxQpMap.end())
        {
            return it->second;
        }
        if (create)
        {
            // create new rx qp
            Ptr<RdmaRxQueuePair> q = CreateObject<RdmaRxQueuePair>();
            // init the qp
            q->sip = sip;
            q->dip = dip;
            q->sport = sport;
            q->dport = dport;
            q->m_ecn_source.qIndex = pg;
            // store in map
            m_rxQpMap[key] = q;
            return q;
        }
#ifdef NS3_MTP
    }
#endif
    return nullptr;
}

uint32_t
RdmaHw::GetNicIdxOfRxQp(Ptr<RdmaRxQueuePair> q)
{
    // BUG就出现在这里了，首先要判断m_rtTable[q->dip]是否存在，若不存在就去判断m_rtTable_nxthop_nvswitch是否存在，如果都不存在，那么就输出错误
    // auto &v = m_rtTable[q->dip];

    if (m_rtTable.count(q->dip) != 0)
    {
        auto& v = m_rtTable[q->dip];
        if (v.size() > 0)
            return v[q->GetHash() % v.size()];
        else
            NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
    }
    else if (m_rtTable_nxthop_nvswitch.count(q->dip) != 0)
    {
        auto& v = m_rtTable_nxthop_nvswitch[q->dip];
        if (v.size() > 0)
            return v[q->GetHash() % v.size()];
        else
            NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
    }
    else
    {
        NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
    }
    NS_ASSERT_MSG(false, "We assume at least one NIC is alive");
}

void
RdmaHw::DeleteRxQp(uint32_t dip, uint16_t pg, uint16_t dport)
{
    uint64_t key = ((uint64_t)dip << 32) | ((uint64_t)pg << 16) | (uint64_t)dport;
    m_rxQpMap.erase(key);
}

int
RdmaHw::SendPacketComplete(Ptr<Packet> p, CustomHeader& ch)
{
    uint16_t qIndex = ch.udp.pg;
    uint16_t port = ch.udp.sport;
    // uint32_t seq = ch.udp.seq;
    // uint8_t cnp = (ch.flags >> qbbHeader::FLAG_CNP) & 1;
    // int i;
    Ptr<RdmaQueuePair> qp = GetQp(ch.dip, port, qIndex);
    if (qp == nullptr)
    {
        return 0;
    }
    uint32_t nic_idx = GetNicIdxOfQp(qp);
    Ptr<QbbNetDevice> dev = m_nic[nic_idx].dev;
    SendComplete(qp);
    return 0;
}

void
RdmaHw::SendComplete(Ptr<RdmaQueuePair> qp)
{
    NS_ASSERT(!m_sendCompleteCallback.IsNull());

    m_sendCompleteCallback(qp);
}

int
RdmaHw::ReceiveUdp(Ptr<Packet> p, CustomHeader& ch)
{
    uint8_t ecnbits = ch.GetIpv4EcnBits();

    uint32_t payload_size = p->GetSize() - ch.GetSerializedSize();
    // TODO find corresponding rx queue pair
    Ptr<RdmaRxQueuePair> rxQp =
        GetRxQp(ch.dip, ch.sip, ch.udp.dport, ch.udp.sport, ch.udp.pg, true);
    if (ecnbits != 0)
    {
        rxQp->m_ecn_source.ecnbits |= ecnbits;
        rxQp->m_ecn_source.qfb++;
    }
    rxQp->m_ecn_source.total++;
    rxQp->m_milestone_rx = m_ack_interval;

    int x = ReceiverCheckSeq(ch.udp.seq, rxQp, payload_size);
    // Data-delivery completion: fires the moment the flow's bytes are fully
    // and contiguously received, strictly earlier than RdmaHw::QpComplete
    // (which additionally waits for this packet's own ACK to round-trip
    // back to the sender) -- see RdmaQueuePair.h's m_expectedTotalSize
    // comment for why that distinction matters for measuring FCT.
    if (rxQp->m_expectedTotalSize > 0 && !rxQp->m_dataDeliveryDone &&
        rxQp->ReceiverNextExpectedSeq >= rxQp->m_expectedTotalSize)
    {
        rxQp->m_dataDeliveryDone = true;
        if (!m_rxDataCompleteCallback.IsNull())
            m_rxDataCompleteCallback(ch.sip, ch.dip, ch.udp.sport, ch.udp.dport);
    }
    if (x == 1 || x == 2)
    { // generate ACK or NACK
        SendAckOrNack(rxQp, x == 2, ch.udp.ih, ecnbits != 0, ch.m_tos);
    }
    if (m_ownNotice && m_cc_mode == 1 && ecnbits != 0)
    { // our notice of its own (see rdma-hw.h): only with the setting, so without it nothing changes
        int64_t now = Simulator::Now().GetNanoSeconds();
        if (x == 1 || x == 2)
            rxQp->m_lastNoticeNs = now; // the notice went on the acknowledgement or loss report
        else
        {
            m_cntSilentMarks++;
            if (now - rxQp->m_lastNoticeNs >= (int64_t)m_ownNoticeGapNs)
            {
                rxQp->m_lastNoticeNs = now;
                SendOwnNotice(rxQp);
            }
        }
    }
    if (m_rtxMode == RTX_SELECTIVE_REPEAT)
    {
        // Falcon-style per-packet receive timeout: any sign of life for this
        // flow -- in-order, buffered out-of-order, or duplicate alike --
        // resets the clock. See ArmReceiveTimeout/ReceiveTimeoutFired for why
        // this is needed on top of the event-driven NACK above. Unused (and
        // so zero-cost) under RTX_GO_BACK_N, which has no receiver timer.
        ArmReceiveTimeout(rxQp);
    }
    if (m_lossFix && m_reorderEnabled)
        UpdateGapTimer(rxQp);
    return 0;
}

void
RdmaHw::SendAckOrNack(Ptr<RdmaRxQueuePair> rxQp,
                       bool isNack,
                       const IntHeader& ih,
                       bool ecn,
                       uint8_t tos)
{
    qbbHeader seqh;
    seqh.SetSeq(rxQp->ReceiverNextExpectedSeq);
    seqh.SetPG(rxQp->m_ecn_source.qIndex);
    seqh.SetSport(rxQp->sport);
    seqh.SetDport(rxQp->dport);
    seqh.SetIntHeader(ih);
    if (ecn)
        seqh.SetCnp();
    if (m_rtxMode == RTX_SELECTIVE_REPEAT && m_reorderEnabled)
    {
        // Falcon-style EACK bitmap: bit i set <=> the mtu-aligned segment
        // at ReceiverNextExpectedSeq + i*mtu is already buffered here.
        // Segments are always mtu-aligned relative to the flow's start
        // (GetNxtPacket only ever advances snd_nxt by exactly the size
        // it sent), so this lines up with m_reorderBuf's keys exactly.
        // Under RTX_GO_BACK_N the sender never looks at this bitmap
        // (ReceiveAck only calls RecoverQueue there), so leave it unset.
        uint64_t bitmap = 0;
        uint64_t base = rxQp->ReceiverNextExpectedSeq;
        for (int i = 0; i < 64; i++)
        {
            if (rxQp->m_reorderBuf.count(base + (uint64_t)i * m_mtu))
                bitmap |= (1ULL << i);
        }
        // Our fix B: a report names the whole first gap. A plain map never has bit 0 set (that
        // segment is the missing one), so bit 0 marks "the first gap is (bitmap >> 1) packets long"
        // when the first held segment lies beyond the map.
        if (m_lossFix && isNack && bitmap == 0 && !rxQp->m_reorderBuf.empty())
        {
            uint64_t first = rxQp->m_reorderBuf.begin()->first;
            uint64_t gapPkts = (first - base + m_mtu - 1) / m_mtu;
            bitmap = 1 | (gapPkts << 1);
        }
        seqh.SetSackBitmap(bitmap);
    }

    Ptr<Packet> newp = Create<Packet>(std::max(60 - 14 - 20 - (int)seqh.GetSerializedSize(), 0));
    newp->AddHeader(seqh);

    Ipv4Header head; // Prepare IPv4 header
    head.SetDestination(Ipv4Address(rxQp->dip));
    head.SetSource(Ipv4Address(rxQp->sip));
    head.SetProtocol(isNack ? 0xFD : 0xFC); // ack=0xFC nack=0xFD
    head.SetTtl(64);
    head.SetPayloadSize(newp->GetSize());
    head.SetIdentification(rxQp->m_ipid++);
    // GPU receives the packet and generate ACK with NVLS tag
    if (tos == 4)
        head.SetTos(4);

    newp->AddHeader(head);
    AddHeader(newp, 0x800); // Attach PPP header
    uint32_t did = (rxQp->sip >> 8) & 0xffff;
    // send
    uint32_t nic_idx = GetNicIdxOfRxQp(rxQp);
    m_nic[nic_idx].dev->RdmaEnqueueHighPrioQ(newp);
    // 发送给目标 NVSwitch 的报文
    if (did == m_node->GetId() && m_node->GetNodeType() == 2 && tos == 4)
        m_nic[nic_idx].dev->SwitchAsHostSend();
    else
        m_nic[nic_idx].dev->TriggerTransmit();
}

void
RdmaHw::SendOwnNotice(Ptr<RdmaRxQueuePair> rxQp)
{
    // A congestion notice of its own (protocol 0xFF). fid is the flow's port at the sender, as the
    // acknowledgement's dport; qfb carries the acknowledgement's sport, so a switch hashes the notice
    // exactly as it hashes the flow's acknowledgements (SwitchNode::GetOutDev) and it takes their route.
    CnHeader cn;
    cn.SetQindex(rxQp->m_ecn_source.qIndex);
    cn.SetFlow(rxQp->dport);
    cn.SetECNBits(1);
    cn.SetQfb(rxQp->sport);
    cn.SetTotal(0);
    Ptr<Packet> p = Create<Packet>(std::max(60 - 14 - 20 - (int)cn.GetSerializedSize(), 0));
    p->AddHeader(cn);
    Ipv4Header head;
    head.SetDestination(Ipv4Address(rxQp->dip));
    head.SetSource(Ipv4Address(rxQp->sip));
    head.SetProtocol(0xFF);
    head.SetTtl(64);
    head.SetPayloadSize(p->GetSize());
    head.SetIdentification(0);
    p->AddHeader(head);
    AddHeader(p, 0x800); // Attach PPP header
    uint32_t nic_idx = GetNicIdxOfRxQp(rxQp);
    m_nic[nic_idx].dev->RdmaEnqueueHighPrioQ(p);
    m_nic[nic_idx].dev->TriggerTransmit();
    m_cntOwnNotices++;
}

void
RdmaHw::ArmReceiveTimeout(Ptr<RdmaRxQueuePair> rxQp)
{
    Simulator::Cancel(rxQp->m_recvTimeoutEvent);
    if (rxQp->m_expectedTotalSize > 0 &&
        rxQp->ReceiverNextExpectedSeq >= rxQp->m_expectedTotalSize)
        return; // flow fully delivered here -- nothing left to ever time out on
    rxQp->m_recvTimeoutEvent =
        Simulator::Schedule(NanoSeconds(m_rto_ns), &RdmaHw::ReceiveTimeoutFired, this, rxQp);
}

void
RdmaHw::ReceiveTimeoutFired(Ptr<RdmaRxQueuePair> rxQp)
{
    // Nothing at all arrived for this flow in m_rto_ns -- the event-driven
    // NACK in ReceiveUdp can never fire on its own here, either because the
    // sender already sent everything it has (a mid-stream gap with no later
    // data left to reveal it, or ReceiverCheckSeq's "NACK suppressed by rate
    // limit" case never got a fresh packet to retry on) or because the
    // lost segment(s) were the very last ones sent for this flow (tail
    // loss: no "later" packet ever exists to reveal the gap via SACK at
    // all). Proactively NACK for whatever's still missing instead of
    // waiting for a new arrival that may never come.
    if (rxQp->m_expectedTotalSize > 0 &&
        rxQp->ReceiverNextExpectedSeq >= rxQp->m_expectedTotalSize)
        return; // completed between scheduling and firing; nothing to do
    SendAckOrNack(rxQp, /*isNack=*/true, IntHeader(), /*ecn=*/false, /*tos=*/0);
    // Retry periodically (same cadence) in case this NACK, or the
    // retransmission it triggers, is itself lost.
    ArmReceiveTimeout(rxQp);
}

int
RdmaHw::ReceiveCnp(Ptr<Packet> p, CustomHeader& ch)
{
    // QCN on NIC
    // This is a Congestion signal
    // Then, extract data from the congestion packet.
    // We assume, without verify, the packet is destinated to me
    if (m_cc_mode == 1)
    { // our notice of its own (SendOwnNotice): read by DCQCN only, as the acknowledgement's notice is
        Ptr<RdmaQueuePair> own = GetQp(ch.sip, ch.cnp.fid, ch.cnp.qIndex);
        if (own == nullptr)
            return 0; // the flow has ended here
        m_cntOwnNoticesIn++;
        qp_cnp[GetQpKey(own->dip.Get(), own->sport, own->m_pg)]++;
        cnp_received_mlx(own);
        return 0;
    }
    uint32_t qIndex = ch.cnp.qIndex;
    if (qIndex == 1)
    { // DCTCP
        return 0;
    }
    uint16_t udpport = ch.cnp.fid; // corresponds to the sport
    // uint8_t ecnbits = ch.cnp.ecnBits;
    // uint16_t qfb = ch.cnp.qfb;
    // uint16_t total = ch.cnp.total;

    // uint32_t i;
    // get qp
    Ptr<RdmaQueuePair> qp = GetQp(ch.sip, udpport, qIndex);
    if (qp == nullptr)
        std::cout << "ERROR: QCN NIC cannot find the flow\n";
    // get nic
    uint32_t nic_idx = GetNicIdxOfQp(qp);
    Ptr<QbbNetDevice> dev = m_nic[nic_idx].dev;

    if (qp->m_rate == 0) // lazy initialization
    {
        qp->m_rate = dev->GetDataRate();
        if (m_cc_mode == 1)
        {
            qp->mlx.m_targetRate = dev->GetDataRate();
        }
        else if (m_cc_mode == 3)
        {
            qp->hp.m_curRate = dev->GetDataRate();
            if (m_multipleRate)
            {
                for (uint32_t i = 0; i < IntHeader::maxHop; i++)
                    qp->hp.hopState[i].Rc = dev->GetDataRate();
            }
        }
        else if (m_cc_mode == 7)
        {
            qp->tmly.m_curRate = dev->GetDataRate();
        }
        else if (m_cc_mode == 10)
        {
            qp->hpccPint.m_curRate = dev->GetDataRate();
        }
    }
    return 0;
}

int
RdmaHw::ReceiveAck(Ptr<Packet> p, CustomHeader& ch)
{
    uint16_t qIndex = ch.ack.pg;
    uint16_t port = ch.ack.dport;
    uint64_t seq = ch.ack.seq;
    uint8_t cnp = (ch.ack.flags >> qbbHeader::FLAG_CNP) & 1;

    // int i;
    Ptr<RdmaQueuePair> qp = GetQp(ch.sip, port, qIndex);
    if (qp == nullptr)
    {
        return 0;
    }

    uint32_t nic_idx = GetNicIdxOfQp(qp);
    Ptr<QbbNetDevice> dev = m_nic[nic_idx].dev;
    uint64_t unaBefore = qp->snd_una;
    if (m_ack_interval == 0)
        std::cout << "ERROR: shouldn't receive ack\n";
    else
    {
        if (!m_backto0)
        {
            qp->Acknowledge(seq);
        }
        else
        {
            uint64_t goback_seq = seq / m_chunk * m_chunk;
            qp->Acknowledge(goback_seq);
        }
        if (qp->IsFinished())
        {
            QpComplete(qp);
        }
    }
    if (qp->snd_una > qp->snd_nxt)
    {
        // Confirmed beyond what is being sent (after a go-back the receiver held the rest). As received,
        // snd_nxt stays below snd_una: GetOnTheFly (unsigned) wraps and the sender stops for good. Our fix
        // (found 2026-12-02 by Claude chat's review): sending resumes from the confirmed point.
        qp->m_ackPastNext++;
        if (m_lossFix)
            qp->snd_nxt = qp->snd_una;
    }
    if (m_rtxMode == RTX_GO_BACK_N)
    {
        if (ch.l3Prot == 0xFD && !m_lossFix) // NACK, as received: always go back
            RecoverQueue(qp);
        else if (ch.l3Prot == 0xFD)
        {
            // Our fix A: a stale report is ignored: one older than what the sender already knows
            // arrived, or a repeat of the last go-back's report within one round trip (it crossed
            // the resend).
            Time rtt = NanoSeconds(qp->m_baseRtt > 0 ? (double)qp->m_baseRtt : m_nack_interval * 1000.0);
            bool repeat = seq == qp->m_lastGoBackSeq && Simulator::Now() - qp->m_lastGoBackTime < rtt;
            if (seq < qp->snd_una || repeat)
                m_cntStaleIgnored++;
            else
            {
                RecoverQueue(qp);
                qp->m_lastGoBackSeq = seq;
                qp->m_lastGoBackTime = Simulator::Now();
            }
        }
    }
    else
    {
        // Both ACK and NACK carry the receiver's current SACK bitmap
        // (whatever it currently has buffered past its cumulative point) --
        // always update the sacked bookkeeping from it, so nothing already
        // confirmed-delivered out of order ever gets redundantly
        // retransmitted. Only a real NACK (ch.l3Prot==0xFD -- a
        // confirmed loss per ReceiverCheckSeq, never fired for ordinary
        // in-flight reordering, see its comments) is treated as evidence
        // strong enough to immediately retransmit the head-of-line hole; an
        // ACK's bitmap is bookkeeping only, to avoid turning normal
        // adaptive-routing reordering into spurious fast retransmits.
        ProcessSack(qp, seq, ch.ack.sackBitmap, ch.l3Prot == 0xFD);
    }
    if (m_lossFix && qp->snd_una != unaBefore)
        ArmSenderTimer(qp, true);

    // handle cnp
    if (cnp)
    {
        uint64_t key = GetQpKey(qp->dip.Get(), qp->sport, qp->m_pg);
        qp_cnp[key]++; // update for the number of cnp this qp has received
        if (m_cc_mode == 1)
        { // mlx version
            cnp_received_mlx(qp);
        }
    }

    if (m_cc_mode == 3)
    {
        HandleAckHp(qp, p, ch);
    }
    else if (m_cc_mode == 7)
    {
        HandleAckTimely(qp, p, ch);
    }
    else if (m_cc_mode == 8)
    {
        HandleAckDctcp(qp, p, ch);
    }
    else if (m_cc_mode == 10)
    {
        HandleAckHpPint(qp, p, ch);
    }
    // uint32_t sip = ch.sip;
    // uint32_t sid = (sip >> 8) & 0xffff;
    uint32_t dip = ch.dip;
    uint32_t did = (dip >> 8) & 0xffff;
    // ACK may advance the on-the-fly window, allowing more packets to send
    if (did == m_node->GetId() && m_node->GetNodeType() == 2)
        m_nic[nic_idx].dev->SwitchAsHostSend();
    else
        m_nic[nic_idx].dev->TriggerTransmit();
    // std:://cout << "ack triggere transmitted\n";
    return 0;
}

int
RdmaHw::Receive(Ptr<Packet> p, CustomHeader& ch)
{
    if (ch.l3Prot == 0x11)
    { // UDP
        ReceiveUdp(p, ch);
    }
    else if (ch.l3Prot == 0xFF)
    { // CNP
        ReceiveCnp(p, ch);
    }
    else if (ch.l3Prot == 0xFD)
    { // NACK
        ReceiveAck(p, ch);
    }
    else if (ch.l3Prot == 0xFC)
    { // ACK
        ReceiveAck(p, ch);
    }
    return 0;
}

int
RdmaHw::ReceiverCheckSeq(uint64_t seq, Ptr<RdmaRxQueuePair> q, uint32_t size)
{
    uint64_t expected = q->ReceiverNextExpectedSeq;
    if (seq == expected)
    {
        q->ReceiverNextExpectedSeq = expected + size;
        if (m_reorderEnabled)
        {
            // Drain any out-of-order arrivals that are now contiguous.
            while (true)
            {
                auto it = q->m_reorderBuf.find(q->ReceiverNextExpectedSeq);
                if (it == q->m_reorderBuf.end())
                    break;
                q->ReceiverNextExpectedSeq += it->second;
                if (m_lossFix)
                    q->m_reorderArr.erase(it->first);
                q->m_reorderBuf.erase(it);
            }
        }
        if (q->ReceiverNextExpectedSeq >= (uint64_t)q->m_milestone_rx)
        {
            q->m_milestone_rx += m_ack_interval;
            return 1; // Generate ACK
        }
        else if (q->ReceiverNextExpectedSeq % (uint64_t)m_chunk == 0)
        {
            return 1;
        }
        else
        {
            return 5;
        }
    }
    else if (seq > expected)
    {
        uint64_t gapPkts = (seq - expected + m_mtu - 1) / m_mtu; // bookkeeping: the true gap
        if (gapPkts > q->m_maxGapPkts)
            q->m_maxGapPkts = gapPkts;
        if (m_reorderEnabled)
        {
            if (q->m_reorderBuf.count(seq))
                return 3; // duplicate out-of-order arrival (e.g. a spurious retransmit), ignore
            uint64_t gapBytes = seq - expected;
            uint64_t capacityBytes = (uint64_t)m_reorderBufferPackets * (uint64_t)m_mtu;
            if (gapBytes <= capacityBytes)
            {
                q->m_reorderBuf[seq] = size;
                if (m_lossFix)
                    q->m_reorderArr[seq] = Simulator::Now();
                uint64_t depthPkts = (gapBytes + m_mtu - 1) / m_mtu;
                if (depthPkts > q->m_maxReorderDepthPkts)
                    q->m_maxReorderDepthPkts = depthPkts;
                return 5; // buffered -- within tolerance, not (yet) confirmed loss; no
                          // signal sent here so legitimate in-flight reordering under
                          // adaptive/multipath routing never looks like a NACK. The
                          // sender still learns this segment is sacked the next time
                          // ANY ack/nack for this flow goes out (the bitmap always
                          // reflects the current reorder buffer, not just what
                          // triggered this particular packet) -- see ReceiveUdp.
            }
            // else: gap wider than the buffer can hold -- real, confirmed loss
            // (fall through to the NACK path below).
        }
        // Generate NACK: this path is only reached for a confirmed loss --
        // either reordering tolerance is off (any gap is a real loss) or the
        // gap just exceeded what the reorder buffer could hold. Rate-limited
        // the same as before; the caller attaches the current SACK bitmap.
        if (Simulator::Now() >= q->m_nackTimer || q->m_lastNACK != expected)
        {
            q->m_nackTimer = Simulator::Now() + MicroSeconds(m_nack_interval);
            q->m_lastNACK = expected;
            if (m_backto0)
            {
                q->ReceiverNextExpectedSeq = q->ReceiverNextExpectedSeq / m_chunk * m_chunk;
            }
            return 2;
        }
        else
            return 4;
    }
    else
    {
        // Duplicate.
        return 3;
    }
}

void
RdmaHw::AddHeader(Ptr<Packet> p, uint16_t protocolNumber)
{
    PppHeader ppp;
    ppp.SetProtocol(EtherToPpp(protocolNumber));
    p->AddHeader(ppp);
}

uint16_t
RdmaHw::EtherToPpp(uint16_t proto)
{
    switch (proto)
    {
    case 0x0800:
        return 0x0021; // IPv4
    case 0x86DD:
        return 0x0057; // IPv6
    default:
        NS_ASSERT_MSG(false, "PPP Protocol number not defined!");
    }
    return 0;
}

void
RdmaHw::RecoverQueue(Ptr<RdmaQueuePair> qp)
{
    qp->m_goBacks++;
    qp->snd_nxt = qp->snd_una;
}

void
RdmaHw::QueueForRetransmit(Ptr<RdmaQueuePair> qp, uint64_t seq, uint32_t size)
{
    qp->m_retransmitQueue[seq] = size; // idempotent: harmless if already queued
}

void
RdmaHw::ProcessSack(Ptr<RdmaQueuePair> qp, uint64_t cumAck, uint64_t sackBitmap, bool confirmedLoss)
{
    // Our fix B: bit 0 set (never so in a plain map) names a first gap wider than the map.
    uint64_t gapPkts = 0;
    if (m_lossFix && (sackBitmap & 1))
    {
        gapPkts = sackBitmap >> 1;
        sackBitmap = 0;
    }
    uint64_t firstHeld = 0; // the map's first held segment (bit index; 0 = none)
    // Passive bookkeeping, from every ACK and NACK alike: whatever the
    // bitmap proves the receiver already has out of order is sacked, so a
    // future confirmed-loss NACK will never redundantly retransmit it.
    for (int i = 0; i < 64 && sackBitmap != 0; i++, sackBitmap >>= 1)
    {
        if (!(sackBitmap & 1))
            continue;
        if (firstHeld == 0)
            firstHeld = (uint64_t)i;
        uint64_t s = cumAck + (uint64_t)i * m_mtu;
        auto it = qp->m_outstanding.find(s);
        if (it != qp->m_outstanding.end())
            it->second.sacked = true;
        qp->m_retransmitQueue.erase(s);
    }

    if (!confirmedLoss)
        return; // an ordinary ACK's bitmap is informational only -- see
                // ReceiveAck's comment on why only a real NACK triggers
                // immediate retransmission.

    if (m_lossFix)
    {
        // Our fix B: resend the whole first gap at once (up to the first held segment; with nothing
        // held, everything unconfirmed). A stale report, older than what the sender already knows
        // arrived, is ignored.
        if (cumAck < qp->snd_una)
        {
            m_cntStaleIgnored++;
            return;
        }
        uint64_t to = gapPkts ? cumAck + gapPkts * m_mtu
                              : (firstHeld ? cumAck + firstHeld * m_mtu : qp->snd_nxt);
        ResendGap(qp, cumAck, to);
        return;
    }

    // A real NACK is confirmed evidence that the oldest outstanding byte
    // (exactly at cumAck, by definition never itself sacked -- see
    // ReceiveUdp's bitmap-building comment) is genuinely lost, not merely
    // still in flight on a longer path. Retransmit just that segment now,
    // instead of waiting for its PTO -- this is the fast path; anything else
    // still outstanding above it is left alone unless its own PTO fires or a
    // later SACK proves it missing too.
    auto it = qp->m_outstanding.find(cumAck);
    if (it != qp->m_outstanding.end() && !it->second.sacked)
    {
        QueueForRetransmit(qp, cumAck, it->second.size);
        uint32_t nic_idx = GetNicIdxOfQp(qp);
        m_nic[nic_idx].dev->TriggerTransmit();
    }
}

// --- Our loss-recovery fixes (scratch/longcable/, faults A and B) ---

void
RdmaHw::ArmSenderTimer(Ptr<RdmaQueuePair> qp, bool restart)
{
    // Runs only while something is unconfirmed; restarts when the in-order point advances.
    if (m_senderRtoNs <= 0 || qp->IsFinished())
    {
        Simulator::Cancel(qp->m_rtoEvent);
        return;
    }
    bool unconfirmed = qp->snd_nxt > qp->snd_una || !qp->m_retransmitQueue.empty();
    if (!unconfirmed)
    {
        Simulator::Cancel(qp->m_rtoEvent);
        return;
    }
    if (restart || !qp->m_rtoEvent.IsPending())
    {
        Simulator::Cancel(qp->m_rtoEvent);
        qp->m_rtoEvent =
            Simulator::Schedule(NanoSeconds(m_senderRtoNs), &RdmaHw::SenderTimerFired, this, qp);
    }
}

void
RdmaHw::SenderTimerFired(Ptr<RdmaQueuePair> qp)
{
    // No progress for a whole timer: go-back-N goes back to the oldest unconfirmed packet;
    // selective repeat resends that packet.
    if (qp->IsFinished() || (qp->snd_nxt <= qp->snd_una && qp->m_retransmitQueue.empty()))
        return;
    m_cntSenderTimeouts++;
    if (m_rtxMode == RTX_GO_BACK_N)
    {
        RecoverQueue(qp);
        qp->m_lastGoBackSeq = qp->snd_una;
        qp->m_lastGoBackTime = Simulator::Now();
    }
    else
    {
        auto it = qp->m_outstanding.lower_bound(qp->snd_una);
        if (it != qp->m_outstanding.end())
            QueueForRetransmit(qp, it->first, it->second.size);
    }
    ArmSenderTimer(qp, true);
    uint32_t nic_idx = GetNicIdxOfQp(qp);
    m_nic[nic_idx].dev->TriggerTransmit();
}

void
RdmaHw::UpdateGapTimer(Ptr<RdmaRxQueuePair> rxQp)
{
    // A gap is reported once it is older than the loss threshold. Its age counts from the arrival
    // of the first segment held beyond it; arrivals that leave it open do not restart the timer.
    uint64_t expected = rxQp->ReceiverNextExpectedSeq;
    if (rxQp->m_gapAt != UINT64_MAX && (rxQp->m_reorderBuf.empty() || rxQp->m_gapAt != expected))
    {
        // the gap it was timing closed: note how long it stayed open
        uint64_t age = (uint64_t)(Simulator::Now() - rxQp->m_gapSince).GetNanoSeconds();
        if (age > rxQp->m_maxGapAgeNs)
            rxQp->m_maxGapAgeNs = age;
        static const double edges[7] = {5, 10, 12, 15, 20, 30, 60};
        int b = 0;
        while (b < 7 && age / 1e6 >= edges[b])
            b++;
        m_gapAgeHist[b]++;
    }
    if (rxQp->m_reorderBuf.empty())
    {
        Simulator::Cancel(rxQp->m_gapEvent);
        rxQp->m_gapAt = UINT64_MAX;
        return;
    }
    if (rxQp->m_gapAt == expected)
        return;
    rxQp->m_gapAt = expected;
    auto a = rxQp->m_reorderArr.begin();
    rxQp->m_gapSince = a != rxQp->m_reorderArr.end() ? a->second : Simulator::Now();
    Time due = rxQp->m_gapSince + NanoSeconds(m_lossThresholdNs) - Simulator::Now();
    if (due.IsNegative())
        due = Seconds(0);
    Simulator::Cancel(rxQp->m_gapEvent);
    rxQp->m_gapEvent = Simulator::Schedule(due, &RdmaHw::GapTimerFired, this, rxQp);
}

void
RdmaHw::GapTimerFired(Ptr<RdmaRxQueuePair> rxQp)
{
    uint64_t expected = rxQp->ReceiverNextExpectedSeq;
    if (rxQp->m_reorderBuf.empty() || rxQp->m_gapAt != expected)
        return; // closed meanwhile; UpdateGapTimer handles any new gap
    if (rxQp->m_expectedTotalSize > 0 && expected >= rxQp->m_expectedTotalSize)
        return;
    Time now = Simulator::Now();
    if (rxQp->m_lastNACK == expected && now < rxQp->m_nackTimer)
    {
        // a report for this gap went out recently: repeat no sooner than the interval
        rxQp->m_gapEvent =
            Simulator::Schedule(rxQp->m_nackTimer - now, &RdmaHw::GapTimerFired, this, rxQp);
        return;
    }
    rxQp->m_nackTimer = now + MicroSeconds(m_nack_interval);
    rxQp->m_lastNACK = expected;
    m_cntGapReports++;
    SendAckOrNack(rxQp, /*isNack=*/true, IntHeader(), /*ecn=*/false, /*tos=*/0);
    rxQp->m_gapEvent =
        Simulator::Schedule(MicroSeconds(m_nack_interval), &RdmaHw::GapTimerFired, this, rxQp);
}

void
RdmaHw::ResendGap(Ptr<RdmaQueuePair> qp, uint64_t from, uint64_t to)
{
    // Every unconfirmed segment in [from, to) that is not known held and was not sent (or resent)
    // within the loss threshold: a segment sent more recently may still be on its way.
    Time now = Simulator::Now();
    Time recent = NanoSeconds(m_lossThresholdNs);
    bool any = false;
    for (auto it = qp->m_outstanding.lower_bound(from); it != qp->m_outstanding.end() && it->first < to;
         ++it)
    {
        if (it->second.sacked || now - it->second.sentTime < recent)
            continue;
        QueueForRetransmit(qp, it->first, it->second.size);
        any = true;
    }
    if (any)
    {
        uint32_t nic_idx = GetNicIdxOfQp(qp);
        m_nic[nic_idx].dev->TriggerTransmit();
    }
}

void
RdmaHw::QpComplete(Ptr<RdmaQueuePair> qp)
{
    NS_ASSERT(!m_qpCompleteCallback.IsNull());
    Simulator::Cancel(qp->m_rtoEvent);
    if (m_cc_mode == 1)
    {
        Simulator::Cancel(qp->mlx.m_eventUpdateAlpha);
        Simulator::Cancel(qp->mlx.m_eventDecreaseRate);
        Simulator::Cancel(qp->mlx.m_rpTimer);
    }

    // This callback will log info
    // It may also delete the rxQp on the receiver
    m_qpCompleteCallback(qp);

    qp->m_notifyAppFinish();

    // delete the qp
    DeleteQueuePair(qp);
}

void
RdmaHw::SetLinkDown(Ptr<QbbNetDevice> dev)
{
    printf("RdmaHw: node:%u a link down\n", m_node->GetId());
}

void
RdmaHw::AddTableEntry(Ipv4Address& dstAddr, uint32_t intf_idx, bool is_nvswitch)
{
    uint32_t dip = dstAddr.Get();
    if (is_nvswitch == false)
        m_rtTable[dip].push_back(intf_idx);
    else
    {
        m_rtTable_nxthop_nvswitch[dip].push_back(intf_idx);
    }
}

void
RdmaHw::ClearTable()
{
    m_rtTable.clear();
    m_rtTable_nxthop_nvswitch.clear();
}

void
RdmaHw::RedistributeQp()
{
    // clear old qpGrp
    for (uint32_t i = 0; i < m_nic.size(); i++)
    {
        if (m_nic[i].dev == nullptr)
            continue;
        m_nic[i].qpGrp->Clear();
    }

    // redistribute qp
    for (auto& it : m_qpMap)
    {
        Ptr<RdmaQueuePair> qp = it.second;
        uint32_t nic_idx = GetNicIdxOfQp(qp);
        m_nic[nic_idx].qpGrp->AddQp(qp);
        // Notify Nic
        m_nic[nic_idx].dev->ReassignedQp(qp);
    }
}

Ptr<Packet>
RdmaHw::BuildDataPacket(Ptr<RdmaQueuePair> qp, uint64_t seq, uint32_t payload_size)
{
    Ptr<Packet> p = Create<Packet>(payload_size);
    // add SimpleSeqTsHeader
    SimpleSeqTsHeader seqTs;
    seqTs.SetSeq(seq);
    seqTs.SetPG(qp->m_pg);
    p->AddHeader(seqTs);
    // add udp header
    UdpHeader udpHeader;
    udpHeader.SetDestinationPort(qp->dport);
    udpHeader.SetSourcePort(qp->sport);
    p->AddHeader(udpHeader);
    // add ipv4 header
    Ipv4Header ipHeader;
    ipHeader.SetSource(qp->sip);
    ipHeader.SetDestination(qp->dip);
    ipHeader.SetProtocol(0x11);
    ipHeader.SetPayloadSize(p->GetSize());
    ipHeader.SetTtl(64);
    // nvls <-> ToS, ToS = 1 -> NVLS enable
    if (qp->nvls_enable == 1)
        ipHeader.SetTos(4);
    else
        ipHeader.SetTos(0);
    ipHeader.SetIdentification(qp->m_ipid);
    p->AddHeader(ipHeader);
    // add ppp header
    PppHeader ppp;
    ppp.SetProtocol(0x0021); // EtherToPpp(0x800), see point-to-point-net-device.cc
    p->AddHeader(ppp);

    qp->m_ipid++;
    return p;
}

Ptr<Packet>
RdmaHw::GetNxtPacket(Ptr<RdmaQueuePair> qp)
{
    // Falcon-style selective retransmission: drain the retransmit queue
    // first, ahead of any new data -- see RdmaQueuePair::m_retransmitQueue.
    // This deliberately bypasses IsWinBound()/GetBytesLeft() (the caller,
    // RdmaEgressQueue::GetNextQindex, lets a qp through on a pending
    // retransmit alone): a lost segment at the head of a full window has to
    // be resendable even though no new data could be.
    while (!qp->m_retransmitQueue.empty())
    {
        auto it = qp->m_retransmitQueue.begin();
        uint64_t seq = it->first;
        uint32_t payload_size = it->second;
        qp->m_retransmitQueue.erase(it);
        if (seq + payload_size <= qp->snd_una)
            continue; // stale: cumulatively acked since this was queued
        auto oit = qp->m_outstanding.find(seq);
        if (oit != qp->m_outstanding.end())
        {
            oit->second.sentTime = Simulator::Now();
            oit->second.sacked = false;
        }
        if (m_lossFix)
            ArmSenderTimer(qp, false);
        return BuildDataPacket(qp, seq, payload_size);
    }

    uint64_t payload_size = qp->GetBytesLeft();
    if ((uint64_t)m_mtu < payload_size)
        payload_size = m_mtu;
    uint64_t seq = qp->snd_nxt;
    qp->m_outstanding[seq] = {(uint32_t)payload_size, Simulator::Now(), false};
    // update state
    qp->snd_nxt += payload_size;
    if (m_lossFix)
        ArmSenderTimer(qp, false);
    // std::cout << "current snd_nxt is: " << qp->snd_nxt << ", the window is: " << qp->m_win <<
    // std::endl;

    return BuildDataPacket(qp, seq, (uint32_t)payload_size);
}

void
RdmaHw::PktSent(Ptr<RdmaQueuePair> qp, Ptr<Packet> pkt, Time interframeGap)
{
    qp->lastPktSize = pkt->GetSize();
    UpdateNextAvail(qp, interframeGap, pkt->GetSize());
}

void
RdmaHw::UpdateNextAvail(Ptr<RdmaQueuePair> qp, Time interframeGap, uint32_t pkt_size)
{
    Time sendingTime;
    if (m_rateBound)
        sendingTime = interframeGap + qp->m_rate.CalculateBytesTxTime(pkt_size);
    else
        sendingTime = interframeGap + qp->m_max_rate.CalculateBytesTxTime(pkt_size);
    qp->m_nextAvail = Simulator::Now() + sendingTime;
}

void
RdmaHw::ChangeRate(Ptr<RdmaQueuePair> qp, DataRate new_rate)
{
#if 1
    Time sendingTime = qp->m_rate.CalculateBytesTxTime(qp->lastPktSize);
    Time new_sendintTime = new_rate.CalculateBytesTxTime(qp->lastPktSize);
    qp->m_nextAvail = qp->m_nextAvail + new_sendintTime - sendingTime;
    // update nic's next avail event
    uint32_t nic_idx = GetNicIdxOfQp(qp);
    m_nic[nic_idx].dev->UpdateNextAvail(qp->m_nextAvail);
#endif

    // change to new rate
    qp->m_rate = new_rate;
}

/**
 * when nic send a packet, update the bytes it has sent
 */
void
RdmaHw::UpdateTxBytes(uint32_t port_id, uint64_t bytes)
{
    tx_bytes[port_id] += bytes;
}

/**
 * output format:
 * time, host_id, port_id, bandwidth
 */
void
RdmaHw::PrintHostBW(FILE* bw_output, uint32_t bw_mon_interval)
{
    for (size_t i = 0; i < m_nic.size(); ++i)
    {
        if (tx_bytes[i] == last_tx_bytes[i])
        {
            continue;
        }
        double bw = (tx_bytes[i] - last_tx_bytes[i]) * 8 * 1e6 / (bw_mon_interval); // bit/s
        bw = bw * 1.0 / 1e9;                                                        // Gbps
        fprintf(bw_output,
                "%lu, %u, %lu, %f\n",
                Simulator::Now().GetTimeStep(),
                m_node->GetId(),
                i,
                bw);
        fflush(bw_output);
        last_tx_bytes[i] = tx_bytes[i];
    }
}

/**
 * output format:
 * time, src, dst, sport, dport, size, rate
 */
void
RdmaHw::PrintQPRate(FILE* rate_output)
{
    std::unordered_map<uint64_t, Ptr<RdmaQueuePair>>::iterator it = m_qpMap.begin();
    for (; it != m_qpMap.end(); it++)
    {
        Ptr<RdmaQueuePair> qp = it->second;
        uint64_t key = it->first;
        if (qp->m_rate.GetBitRate() == last_qp_rate[key])
        {
            continue;
        }
        fprintf(rate_output,
                "%lu, %u, %u, %u, %u, %lu, %lu\n",
                Simulator::Now().GetTimeStep(),
                qp->m_src,
                qp->m_dest,
                qp->sport,
                qp->dport,
                qp->m_size,
                qp->m_rate.GetBitRate());
        fflush(rate_output);
        last_qp_rate[key] = qp->m_rate.GetBitRate();
    }
}

/**
 * output format:
 * time, src, dst, sport, dport, size, cnp_number
 */
void
RdmaHw::PrintQPCnpNumber(FILE* cnp_output)
{
    std::unordered_map<uint64_t, Ptr<RdmaQueuePair>>::iterator it = m_qpMap.begin();
    for (; it != m_qpMap.end(); it++)
    {
        Ptr<RdmaQueuePair> qp = it->second;
        uint64_t key = it->first;
        if (qp_cnp[key] != last_qp_cnp[key])
        {
            fprintf(cnp_output,
                    "%lu, %u, %u, %u, %u, %lu, %u\n",
                    Simulator::Now().GetTimeStep(),
                    qp->m_src,
                    qp->m_dest,
                    qp->sport,
                    qp->dport,
                    qp->m_size,
                    qp_cnp[key]);
            fflush(cnp_output);
            last_qp_cnp[key] = qp_cnp[key];
        }
    }
}

#define PRINT_LOG 0

/******************************
 * Mellanox's version of DCQCN
 *****************************/
void
RdmaHw::UpdateAlphaMlx(Ptr<RdmaQueuePair> q)
{
#if PRINT_LOG
// printf("%lu alpha update: %08x %08x %u %u %.6lf->", Simulator::Now().GetTimeStep(), q->sip.Get(),
// q->dip.Get(), q->sport, q->dport, q->mlx.m_alpha);
#endif
    if (q->mlx.m_alpha_cnp_arrived)
    {
        q->mlx.m_alpha = (1 - m_g) * q->mlx.m_alpha + m_g; // binary feedback
    }
    else
    {
        q->mlx.m_alpha = (1 - m_g) * q->mlx.m_alpha; // binary feedback
    }
#if PRINT_LOG
// printf("%.6lf\n", q->mlx.m_alpha);
#endif
    q->mlx.m_alpha_cnp_arrived = false; // clear the CNP_arrived bit
    ScheduleUpdateAlphaMlx(q);
}

void
RdmaHw::ScheduleUpdateAlphaMlx(Ptr<RdmaQueuePair> q)
{
    q->mlx.m_eventUpdateAlpha = Simulator::Schedule(MicroSeconds(m_alpha_resume_interval),
                                                    &RdmaHw::UpdateAlphaMlx,
                                                    this,
                                                    q);
}

void
RdmaHw::cnp_received_mlx(Ptr<RdmaQueuePair> q)
{
    q->mlx.m_alpha_cnp_arrived = true;    // set CNP_arrived bit for alpha update
    q->mlx.m_decrease_cnp_arrived = true; // set CNP_arrived bit for rate decrease
    if (q->mlx.m_first_cnp)
    {
        // init alpha
        q->mlx.m_alpha = 1;
        q->mlx.m_alpha_cnp_arrived = false;
        // schedule alpha update
        ScheduleUpdateAlphaMlx(q);
        // schedule rate decrease
        ScheduleDecreaseRateMlx(q, 1); // add 1 ns to make sure rate decrease is after alpha update
        // set rate on first CNP
        double bps = m_rateOnFirstCNP * q->m_rate.GetBitRate();
        q->mlx.m_targetRate = q->m_rate = DataRate((uint64_t)bps);
        q->mlx.m_first_cnp = false;
    }
}

void
RdmaHw::CheckRateDecreaseMlx(Ptr<RdmaQueuePair> q)
{
    ScheduleDecreaseRateMlx(q, 0);
    if (q->mlx.m_decrease_cnp_arrived)
    {
#if PRINT_LOG
        printf("%lu rate dec: %08x %08x %u %u (%0.3lf %.3lf)->",
               Simulator::Now().GetTimeStep(),
               q->sip.Get(),
               q->dip.Get(),
               q->sport,
               q->dport,
               q->mlx.m_targetRate.GetBitRate() * 1e-9,
               q->m_rate.GetBitRate() * 1e-9);
#endif
        bool clamp = true;
        if (!m_EcnClampTgtRate)
        {
            if (q->mlx.m_rpTimeStage == 0)
                clamp = false;
        }
        if (clamp)
            q->mlx.m_targetRate = q->m_rate;
        q->m_rate = std::max(m_minRate, q->m_rate * (1 - q->mlx.m_alpha / 2));
        // reset rate increase related things
        q->mlx.m_rpTimeStage = 0;
        q->mlx.m_decrease_cnp_arrived = false;
        Simulator::Cancel(q->mlx.m_rpTimer);
        q->mlx.m_rpTimer = Simulator::Schedule(MicroSeconds(m_rpgTimeReset),
                                               &RdmaHw::RateIncEventTimerMlx,
                                               this,
                                               q);
#if PRINT_LOG
        printf("(%.3lf %.3lf)\n",
               q->mlx.m_targetRate.GetBitRate() * 1e-9,
               q->m_rate.GetBitRate() * 1e-9);
#endif
    }
}

void
RdmaHw::ScheduleDecreaseRateMlx(Ptr<RdmaQueuePair> q, uint32_t delta)
{
    q->mlx.m_eventDecreaseRate =
        Simulator::Schedule(MicroSeconds(m_rateDecreaseInterval) + NanoSeconds(delta),
                            &RdmaHw::CheckRateDecreaseMlx,
                            this,
                            q);
}

void
RdmaHw::RateIncEventTimerMlx(Ptr<RdmaQueuePair> q)
{
    q->mlx.m_rpTimer =
        Simulator::Schedule(MicroSeconds(m_rpgTimeReset), &RdmaHw::RateIncEventTimerMlx, this, q);
    RateIncEventMlx(q);
    q->mlx.m_rpTimeStage++;
}

void
RdmaHw::RateIncEventMlx(Ptr<RdmaQueuePair> q)
{
    // check which increase phase: fast recovery, active increase, hyper increase
    if (q->mlx.m_rpTimeStage < m_rpgThreshold)
    { // fast recovery
        FastRecoveryMlx(q);
    }
    else if (q->mlx.m_rpTimeStage == m_rpgThreshold)
    { // active increase
        ActiveIncreaseMlx(q);
    }
    else
    { // hyper increase
        HyperIncreaseMlx(q);
    }
}

void
RdmaHw::FastRecoveryMlx(Ptr<RdmaQueuePair> q)
{
#if PRINT_LOG
    printf("%lu fast recovery: %08x %08x %u %u (%0.3lf %.3lf)->",
           Simulator::Now().GetTimeStep(),
           q->sip.Get(),
           q->dip.Get(),
           q->sport,
           q->dport,
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
    double bps = (q->m_rate.GetBitRate() / 2) + (q->mlx.m_targetRate.GetBitRate() / 2);
    q->m_rate = DataRate((uint64_t)bps);
#if PRINT_LOG
    printf("(%.3lf %.3lf)\n",
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
}

void
RdmaHw::ActiveIncreaseMlx(Ptr<RdmaQueuePair> q)
{
#if PRINT_LOG
    printf("%lu active inc: %08x %08x %u %u (%0.3lf %.3lf)->",
           Simulator::Now().GetTimeStep(),
           q->sip.Get(),
           q->dip.Get(),
           q->sport,
           q->dport,
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
    // get NIC
    uint32_t nic_idx = GetNicIdxOfQp(q);
    Ptr<QbbNetDevice> dev = m_nic[nic_idx].dev;
    // increate rate
    q->mlx.m_targetRate += m_rai;
    if (q->mlx.m_targetRate > dev->GetDataRate())
        q->mlx.m_targetRate = dev->GetDataRate();
    double bps = (q->m_rate.GetBitRate() / 2) + (q->mlx.m_targetRate.GetBitRate() / 2);
    q->m_rate = DataRate((uint64_t)bps);
#if PRINT_LOG
    printf("(%.3lf %.3lf)\n",
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
}

void
RdmaHw::HyperIncreaseMlx(Ptr<RdmaQueuePair> q)
{
#if PRINT_LOG
    printf("%lu hyper inc: %08x %08x %u %u (%0.3lf %.3lf)->",
           Simulator::Now().GetTimeStep(),
           q->sip.Get(),
           q->dip.Get(),
           q->sport,
           q->dport,
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
    // get NIC
    uint32_t nic_idx = GetNicIdxOfQp(q);
    Ptr<QbbNetDevice> dev = m_nic[nic_idx].dev;
    // increate rate
    q->mlx.m_targetRate += m_rhai;
    if (q->mlx.m_targetRate > dev->GetDataRate())
        q->mlx.m_targetRate = dev->GetDataRate();
    double bps = (q->m_rate.GetBitRate() / 2) + (q->mlx.m_targetRate.GetBitRate() / 2);
    q->m_rate = DataRate((uint64_t)bps);
#if PRINT_LOG
    printf("(%.3lf %.3lf)\n",
           q->mlx.m_targetRate.GetBitRate() * 1e-9,
           q->m_rate.GetBitRate() * 1e-9);
#endif
}

/***********************
 * High Precision CC
 ***********************/
void
RdmaHw::HandleAckHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
    uint64_t ack_seq = ch.ack.seq;
    // update rate
    if (ack_seq > qp->hp.m_lastUpdateSeq)
    { // if full RTT feedback is ready, do full update
        UpdateRateHp(qp, p, ch, false);
    }
    else
    { // do fast react
        FastReactHp(qp, p, ch);
    }
}

void
RdmaHw::UpdateRateHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool fast_react)
{
    uint64_t next_seq = qp->snd_nxt;
#if PRINT_LOG
    bool print = !fast_react || true;
#endif
    if (qp->hp.m_lastUpdateSeq == 0)
    { // first RTT
        qp->hp.m_lastUpdateSeq = next_seq;
        // store INT
        IntHeader& ih = ch.ack.ih;
        NS_ASSERT(ih.IntHeader_t.nhop <= IntHeader::maxHop);
        for (uint32_t i = 0; i < ih.IntHeader_t.nhop; i++)
            qp->hp.hop[i] = ih.IntHeader_t.hop[i];
#if PRINT_LOG
        if (print)
        {
            printf("%lu %s %08x %08x %u %u [%u,%u,%u]",
                   Simulator::Now().GetTimeStep(),
                   fast_react ? "fast" : "update",
                   qp->sip.Get(),
                   qp->dip.Get(),
                   qp->sport,
                   qp->dport,
                   qp->hp.m_lastUpdateSeq,
                   ch.ack.seq,
                   next_seq);
            for (uint32_t i = 0; i < ih.nhop; i++)
                printf(" %u %lu %lu",
                       ih.hop[i].GetQlen(),
                       ih.hop[i].GetBytes(),
                       ih.hop[i].GetTime());
            printf("\n");
        }
#endif
    }
    else
    {
        // check packet INT
        IntHeader& ih = ch.ack.ih;
        if (ih.IntHeader_t.nhop <= IntHeader::maxHop)
        {
            double max_c = 0;
            // bool inStable = false;
#if PRINT_LOG
            if (print)
                printf("%lu %s %08x %08x %u %u [%u,%u,%u]",
                       Simulator::Now().GetTimeStep(),
                       fast_react ? "fast" : "update",
                       qp->sip.Get(),
                       qp->dip.Get(),
                       qp->sport,
                       qp->dport,
                       qp->hp.m_lastUpdateSeq,
                       ch.ack.seq,
                       next_seq);
#endif
            // check each hop
            double U = 0;
            uint64_t dt = 0;
            bool updated[IntHeader::maxHop] = {false}, updated_any = false;
            NS_ASSERT(ih.IntHeader_t.nhop <= IntHeader::maxHop);
            for (uint32_t i = 0; i < ih.IntHeader_t.nhop; i++)
            {
                if (m_sampleFeedback)
                {
                    if (ih.IntHeader_t.hop[i].GetQlen() == 0 && fast_react)
                        continue;
                }
                updated[i] = updated_any = true;
#if PRINT_LOG
                if (print)
                    printf(" %u(%u) %lu(%lu) %lu(%lu)",
                           ih.hop[i].GetQlen(),
                           qp->hp.hop[i].GetQlen(),
                           ih.hop[i].GetBytes(),
                           qp->hp.hop[i].GetBytes(),
                           ih.hop[i].GetTime(),
                           qp->hp.hop[i].GetTime());
#endif
                uint64_t tau = ih.IntHeader_t.hop[i].GetTimeDelta(qp->hp.hop[i]);
                ;
                double duration = tau * 1e-9;
                double txRate = (ih.IntHeader_t.hop[i].GetBytesDelta(qp->hp.hop[i])) * 8 / duration;
                double u =
                    txRate / ih.IntHeader_t.hop[i].GetLineRate() +
                    (double)std::min(ih.IntHeader_t.hop[i].GetQlen(), qp->hp.hop[i].GetQlen()) *
                        qp->m_max_rate.GetBitRate() / ih.IntHeader_t.hop[i].GetLineRate() /
                        qp->m_win;
#if PRINT_LOG
                if (print)
                    printf(" %.3lf %.3lf", txRate, u);
#endif
                if (!m_multipleRate)
                {
                    // for aggregate (single R)
                    if (u > U)
                    {
                        U = u;
                        dt = tau;
                    }
                }
                else
                {
                    // for per hop (per hop R)
                    if (tau > qp->m_baseRtt)
                        tau = qp->m_baseRtt;
                    qp->hp.hopState[i].u =
                        (qp->hp.hopState[i].u * (qp->m_baseRtt - tau) + u * tau) /
                        double(qp->m_baseRtt);
                }
                qp->hp.hop[i] = ih.IntHeader_t.hop[i];
            }

            DataRate new_rate;
            int32_t new_incStage = 0;
            DataRate new_rate_per_hop[IntHeader::maxHop];
            int32_t new_incStage_per_hop[IntHeader::maxHop];
            if (!m_multipleRate)
            {
                // for aggregate (single R)
                if (updated_any)
                {
                    if (dt > qp->m_baseRtt)
                        dt = qp->m_baseRtt;
                    qp->hp.u = (qp->hp.u * (qp->m_baseRtt - dt) + U * dt) / double(qp->m_baseRtt);
                    max_c = qp->hp.u / m_targetUtil;

                    if (max_c >= 1 || qp->hp.m_incStage >= m_miThresh)
                    {
                        double bps = qp->hp.m_curRate.GetBitRate() / max_c + m_rai.GetBitRate();
                        new_rate = DataRate((uint64_t)bps);
                        new_incStage = 0;
                    }
                    else
                    {
                        new_rate = qp->hp.m_curRate + m_rai;
                        new_incStage = qp->hp.m_incStage + 1;
                    }
                    if (new_rate < m_minRate)
                        new_rate = m_minRate;
                    if (new_rate > qp->m_max_rate)
                        new_rate = qp->m_max_rate;
#if PRINT_LOG
                    if (print)
                        printf(" u=%.6lf U=%.3lf dt=%u max_c=%.3lf", qp->hp.u, U, dt, max_c);
#endif
#if PRINT_LOG
                    if (print)
                        printf(" rate:%.3lf->%.3lf\n",
                               qp->hp.m_curRate.GetBitRate() * 1e-9,
                               new_rate.GetBitRate() * 1e-9);
#endif
                }
            }
            else
            {
                // for per hop (per hop R)
                new_rate = qp->m_max_rate;
                for (uint32_t i = 0; i < ih.IntHeader_t.nhop; i++)
                {
                    if (updated[i])
                    {
                        double c = qp->hp.hopState[i].u / m_targetUtil;
                        if (c >= 1 || qp->hp.hopState[i].incStage >= m_miThresh)
                        {
                            double bps =
                                qp->hp.hopState[i].Rc.GetBitRate() / c + m_rai.GetBitRate();
                            new_rate_per_hop[i] = DataRate((uint64_t)bps);
                            new_incStage_per_hop[i] = 0;
                        }
                        else
                        {
                            new_rate_per_hop[i] = qp->hp.hopState[i].Rc + m_rai;
                            new_incStage_per_hop[i] = qp->hp.hopState[i].incStage + 1;
                        }
                        // bound rate
                        if (new_rate_per_hop[i] < m_minRate)
                            new_rate_per_hop[i] = m_minRate;
                        if (new_rate_per_hop[i] > qp->m_max_rate)
                            new_rate_per_hop[i] = qp->m_max_rate;
                        // find min new_rate
                        if (new_rate_per_hop[i] < new_rate)
                            new_rate = new_rate_per_hop[i];
#if PRINT_LOG
                        if (print)
                            printf(" [%u]u=%.6lf c=%.3lf", i, qp->hp.hopState[i].u, c);
#endif
#if PRINT_LOG
                        if (print)
                            printf(" %.3lf->%.3lf",
                                   qp->hp.hopState[i].Rc.GetBitRate() * 1e-9,
                                   new_rate.GetBitRate() * 1e-9);
#endif
                    }
                    else
                    {
                        if (qp->hp.hopState[i].Rc < new_rate)
                            new_rate = qp->hp.hopState[i].Rc;
                    }
                }
#if PRINT_LOG
                printf("\n");
#endif
            }
            if (updated_any)
                ChangeRate(qp, new_rate);
            if (!fast_react)
            {
                if (updated_any)
                {
                    qp->hp.m_curRate = new_rate;
                    qp->hp.m_incStage = new_incStage;
                }
                if (m_multipleRate)
                {
                    // for per hop (per hop R)
                    for (uint32_t i = 0; i < ih.IntHeader_t.nhop; i++)
                    {
                        if (updated[i])
                        {
                            qp->hp.hopState[i].Rc = new_rate_per_hop[i];
                            qp->hp.hopState[i].incStage = new_incStage_per_hop[i];
                        }
                    }
                }
            }
        }
        if (!fast_react)
        {
            if (next_seq > qp->hp.m_lastUpdateSeq)
                qp->hp.m_lastUpdateSeq = next_seq; //+ rand() % 2 * m_mtu;
        }
    }
}

void
RdmaHw::FastReactHp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
    if (m_fast_react)
        UpdateRateHp(qp, p, ch, true);
}

/**********************
 * TIMELY
 *********************/
void
RdmaHw::HandleAckTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
    uint64_t ack_seq = ch.ack.seq;
    // update rate
    if (ack_seq > qp->tmly.m_lastUpdateSeq)
    { // if full RTT feedback is ready, do full update
        UpdateRateTimely(qp, p, ch, false);
    }
    else
    { // do fast react
        FastReactTimely(qp, p, ch);
    }
}

void
RdmaHw::UpdateRateTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool us)
{
    uint64_t next_seq = qp->snd_nxt;
    uint64_t rtt = Simulator::Now().GetTimeStep() - ch.ack.ih.ts;
#if PRINT_LOG
    bool print = !us;
#endif
    if (qp->tmly.m_lastUpdateSeq != 0)
    { // not first RTT
        int64_t new_rtt_diff = (int64_t)rtt - (int64_t)qp->tmly.lastRtt;
        double rtt_diff = (1 - m_tmly_alpha) * qp->tmly.rttDiff + m_tmly_alpha * new_rtt_diff;
        double gradient = rtt_diff / m_tmly_minRtt;
        bool inc = false;
        double c = 0;
#if PRINT_LOG
        if (print)
            printf("%lu node:%u rtt:%lu rttDiff:%.0lf gradient:%.3lf rate:%.3lf",
                   Simulator::Now().GetTimeStep(),
                   m_node->GetId(),
                   rtt,
                   rtt_diff,
                   gradient,
                   qp->tmly.m_curRate.GetBitRate() * 1e-9);
#endif
        if (rtt < m_tmly_TLow)
        {
            inc = true;
        }
        else if (rtt > m_tmly_THigh)
        {
            c = 1 - m_tmly_beta * (1 - (double)m_tmly_THigh / rtt);
            inc = false;
        }
        else if (gradient <= 0)
        {
            inc = true;
        }
        else
        {
            c = 1 - m_tmly_beta * gradient;
            if (c < 0)
                c = 0;
            inc = false;
        }
        if (inc)
        {
            if (qp->tmly.m_incStage < 5)
            {
                qp->m_rate = qp->tmly.m_curRate + m_rai;
            }
            else
            {
                qp->m_rate = qp->tmly.m_curRate + m_rhai;
            }
            if (qp->m_rate > qp->m_max_rate)
                qp->m_rate = qp->m_max_rate;
            if (!us)
            {
                qp->tmly.m_curRate = qp->m_rate;
                qp->tmly.m_incStage++;
                qp->tmly.rttDiff = rtt_diff;
            }
        }
        else
        {
            qp->m_rate = std::max(m_minRate, qp->tmly.m_curRate * c);
            if (!us)
            {
                qp->tmly.m_curRate = qp->m_rate;
                qp->tmly.m_incStage = 0;
                qp->tmly.rttDiff = rtt_diff;
            }
        }
#if PRINT_LOG
        if (print)
        {
            printf(" %c %.3lf\n", inc ? '^' : 'v', qp->m_rate.GetBitRate() * 1e-9);
        }
#endif
    }
    if (!us && next_seq > qp->tmly.m_lastUpdateSeq)
    {
        qp->tmly.m_lastUpdateSeq = next_seq;
        // update
        qp->tmly.lastRtt = rtt;
    }
}

void
RdmaHw::FastReactTimely(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
}

/**********************
 * DCTCP
 *********************/
void
RdmaHw::HandleAckDctcp(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
    uint64_t ack_seq = ch.ack.seq;
    uint8_t cnp = (ch.ack.flags >> qbbHeader::FLAG_CNP) & 1;
    bool new_batch = false;

    // update alpha
    qp->dctcp.m_ecnCnt += (cnp > 0);
    if (ack_seq > qp->dctcp.m_lastUpdateSeq)
    { // if full RTT feedback is ready, do alpha update
#if PRINT_LOG
        printf("%lu %s %08x %08x %u %u [%u,%u,%u] %.3lf->",
               Simulator::Now().GetTimeStep(),
               "alpha",
               qp->sip.Get(),
               qp->dip.Get(),
               qp->sport,
               qp->dport,
               qp->dctcp.m_lastUpdateSeq,
               ch.ack.seq,
               qp->snd_nxt,
               qp->dctcp.m_alpha);
#endif
        new_batch = true;
        if (qp->dctcp.m_lastUpdateSeq == 0)
        { // first RTT
            qp->dctcp.m_lastUpdateSeq = qp->snd_nxt;
            qp->dctcp.m_batchSizeOfAlpha = qp->snd_nxt / m_mtu + 1;
        }
        else
        {
            double frac = std::min(1.0, double(qp->dctcp.m_ecnCnt) / qp->dctcp.m_batchSizeOfAlpha);
            qp->dctcp.m_alpha = (1 - m_g) * qp->dctcp.m_alpha + m_g * frac;
            qp->dctcp.m_lastUpdateSeq = qp->snd_nxt;
            qp->dctcp.m_ecnCnt = 0;
            qp->dctcp.m_batchSizeOfAlpha = (qp->snd_nxt - ack_seq) / m_mtu + 1;
#if PRINT_LOG
            printf("%.3lf F:%.3lf", qp->dctcp.m_alpha, frac);
#endif
        }
#if PRINT_LOG
        printf("\n");
#endif
    }

    // check cwr exit
    if (qp->dctcp.m_caState == 1)
    {
        if (ack_seq > qp->dctcp.m_highSeq)
            qp->dctcp.m_caState = 0;
    }

    // check if need to reduce rate: ECN and not in CWR
    if (cnp && qp->dctcp.m_caState == 0)
    {
#if PRINT_LOG
        printf("%lu %s %08x %08x %u %u %.3lf->",
               Simulator::Now().GetTimeStep(),
               "rate",
               qp->sip.Get(),
               qp->dip.Get(),
               qp->sport,
               qp->dport,
               qp->m_rate.GetBitRate() * 1e-9);
#endif
        qp->m_rate = std::max(m_minRate, qp->m_rate * (1 - qp->dctcp.m_alpha / 2));
#if PRINT_LOG
        printf("%.3lf\n", qp->m_rate.GetBitRate() * 1e-9);
#endif
        qp->dctcp.m_caState = 1;
        qp->dctcp.m_highSeq = qp->snd_nxt;
    }

    // additive inc
    if (qp->dctcp.m_caState == 0 && new_batch)
        qp->m_rate = std::min(qp->m_max_rate, qp->m_rate + m_dctcp_rai);
}

/*********************
 * HPCC-PINT
 ********************/
void
RdmaHw::SetPintSmplThresh(double p)
{
    pint_smpl_thresh = (uint32_t)(65536 * p);
}

void
RdmaHw::HandleAckHpPint(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch)
{
    uint64_t ack_seq = ch.ack.seq;
    if ((uint32_t)rand() % 65536 >= pint_smpl_thresh)
        return;
    // update rate
    if (ack_seq > qp->hpccPint.m_lastUpdateSeq)
    { // if full RTT feedback is ready, do full update
        UpdateRateHpPint(qp, p, ch, false);
    }
    else
    { // do fast react
        UpdateRateHpPint(qp, p, ch, true);
    }
}

void
RdmaHw::UpdateRateHpPint(Ptr<RdmaQueuePair> qp, Ptr<Packet> p, CustomHeader& ch, bool fast_react)
{
    uint64_t next_seq = qp->snd_nxt;
    if (qp->hpccPint.m_lastUpdateSeq == 0)
    { // first RTT
        qp->hpccPint.m_lastUpdateSeq = next_seq;
    }
    else
    {
        // check packet INT
        IntHeader& ih = ch.ack.ih;
        double U = Pint::decode_u(ih.GetPower());

        DataRate new_rate;
        int32_t new_incStage = 0;
        double max_c = U / m_targetUtil;

        if (max_c >= 1 || qp->hpccPint.m_incStage >= m_miThresh)
        {
            double bps = qp->hpccPint.m_curRate.GetBitRate() / max_c + m_rai.GetBitRate();
            new_rate = DataRate((uint64_t)bps);
            new_incStage = 0;
        }
        else
        {
            new_rate = qp->hpccPint.m_curRate + m_rai;
            new_incStage = qp->hpccPint.m_incStage + 1;
        }
        if (new_rate < m_minRate)
            new_rate = m_minRate;
        if (new_rate > qp->m_max_rate)
            new_rate = qp->m_max_rate;
        ChangeRate(qp, new_rate);
        if (!fast_react)
        {
            qp->hpccPint.m_curRate = new_rate;
            qp->hpccPint.m_incStage = new_incStage;
        }
        if (!fast_react)
        {
            if (next_seq > qp->hpccPint.m_lastUpdateSeq)
                qp->hpccPint.m_lastUpdateSeq = next_seq; //+ rand() % 2 * m_mtu;
        }
    }
}

} // namespace ns3
