/* -*-  Mode: C++; c-file-style: "gnu"; indent-tabs-mode:nil; -*- */
#ifndef LEASE_HEADER_H
#define LEASE_HEADER_H

#include "ns3/buffer.h"
#include "ns3/header.h"

#include <stdint.h>

namespace ns3
{

/**
 * \ingroup Lease
 * \brief Neighbor-to-neighbor congestion lease notification.
 *
 * A switch sends this (refreshed periodically while still congested, never
 * explicitly released -- the receiver lets it expire by timeout) to tell
 * its directly-connected neighbor "my egress link in direction
 * m_congestedDir is congested." The receiver uses this for a 2-hop
 * lookahead: before routing a packet toward that neighbor, it can check
 * whether the neighbor's own predicted next hop for that packet's
 * destination is the leased-congested direction, and steer around it.
 */
class LeaseHeader : public Header
{
  public:
    LeaseHeader(uint8_t congestedDir, uint32_t qlenBytes);
    LeaseHeader();
    virtual ~LeaseHeader();

    void SetCongestedDir(uint8_t dir);
    uint8_t GetCongestedDir() const;
    void SetQLen(uint32_t qlenBytes);
    uint32_t GetQLen() const;

    static TypeId GetTypeId(void);
    virtual TypeId GetInstanceTypeId(void) const;
    virtual void Print(std::ostream& os) const;
    virtual uint32_t GetSerializedSize(void) const;
    virtual void Serialize(Buffer::Iterator start) const;
    virtual uint32_t Deserialize(Buffer::Iterator start);

  private:
    uint8_t m_congestedDir;
    uint32_t m_qlenBytes;
};

}; // namespace ns3

#endif /* LEASE_HEADER_H */
