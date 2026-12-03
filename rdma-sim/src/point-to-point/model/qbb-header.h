// yibo

#ifndef QBB_HEADER_H
#define QBB_HEADER_H

#include "ns3/buffer.h"
#include "ns3/header.h"
#include "ns3/int-header.h"

#include <stdint.h>

namespace ns3
{

/**
 * \ingroup Pause
 * \brief Header for the Congestion Notification Message
 *
 * This class has two fields: The five-tuple flow id and the quantized
 * congestion level. This can be serialized to or deserialzed from a byte
 * buffer.
 */

class qbbHeader : public Header
{
  public:
    enum
    {
        FLAG_CNP = 0
    };

    qbbHeader(uint16_t pg);
    qbbHeader();
    virtual ~qbbHeader();

    // Setters
    /**
     * \param pg The PG
     */
    void SetPG(uint16_t pg);
    void SetSeq(uint64_t seq);
    void SetSport(uint32_t _sport);
    void SetDport(uint32_t _dport);
    void SetTs(uint64_t ts);
    void SetCnp();
    void SetIntHeader(const IntHeader& _ih);
    void SetSackBitmap(uint64_t bitmap);

    // Getters
    /**
     * \return The pg
     */
    uint16_t GetPG() const;
    uint64_t GetSeq() const;
    uint16_t GetPort() const;
    uint16_t GetSport() const;
    uint16_t GetDport() const;
    uint64_t GetTs() const;
    uint8_t GetCnp() const;
    uint64_t GetSackBitmap() const;

    static TypeId GetTypeId(void);
    virtual TypeId GetInstanceTypeId(void) const;
    virtual void Print(std::ostream& os) const;
    virtual uint32_t GetSerializedSize(void) const;
    virtual void Serialize(Buffer::Iterator start) const;
    virtual uint32_t Deserialize(Buffer::Iterator start);
    static uint32_t GetBaseSize(); // size without INT

  private:
    uint16_t sport, dport;
    uint16_t flags;
    uint16_t m_pg;
    uint64_t m_seq; // the qbb sequence number.
    // Falcon-style selective-retransmission EACK bitmap: bit i set means the
    // mtu-aligned segment [m_seq + i*mtu, m_seq + (i+1)*mtu) is already
    // present in the receiver's out-of-order reorder buffer. Covers the
    // first 64 segments past the cumulative ack point; the sender uses this
    // to retransmit only genuinely missing ranges instead of everything
    // since the last cumulative ack (see RdmaHw::ReceiveUdp, where it's
    // built, and RdmaHw::ReceiveAck, where it's consumed).
    uint64_t m_sackBitmap;
    IntHeader ih;
};

}; // namespace ns3

#endif /* QBB_HEADER */
