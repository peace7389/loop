/* -*-  Mode: C++; c-file-style: "gnu"; indent-tabs-mode:nil; -*- */
#include "lease-header.h"

#include "ns3/log.h"

NS_LOG_COMPONENT_DEFINE("LeaseHeader");

namespace ns3
{

NS_OBJECT_ENSURE_REGISTERED(LeaseHeader);

LeaseHeader::LeaseHeader(uint8_t congestedDir, uint32_t qlenBytes)
    : m_congestedDir(congestedDir),
      m_qlenBytes(qlenBytes)
{
}

LeaseHeader::LeaseHeader()
    : m_congestedDir(0),
      m_qlenBytes(0)
{
}

LeaseHeader::~LeaseHeader()
{
}

void
LeaseHeader::SetCongestedDir(uint8_t dir)
{
    m_congestedDir = dir;
}

uint8_t
LeaseHeader::GetCongestedDir() const
{
    return m_congestedDir;
}

void
LeaseHeader::SetQLen(uint32_t qlenBytes)
{
    m_qlenBytes = qlenBytes;
}

uint32_t
LeaseHeader::GetQLen() const
{
    return m_qlenBytes;
}

TypeId
LeaseHeader::GetTypeId(void)
{
    static TypeId tid =
        TypeId("ns3::LeaseHeader").SetParent<Header>().AddConstructor<LeaseHeader>();
    return tid;
}

TypeId
LeaseHeader::GetInstanceTypeId(void) const
{
    return GetTypeId();
}

void
LeaseHeader::Print(std::ostream& os) const
{
    os << "lease congestedDir=" << int(m_congestedDir) << ", qlen=" << m_qlenBytes;
}

uint32_t
LeaseHeader::GetSerializedSize(void) const
{
    return 5;
}

void
LeaseHeader::Serialize(Buffer::Iterator start) const
{
    start.WriteU8(m_congestedDir);
    start.WriteU32(m_qlenBytes);
}

uint32_t
LeaseHeader::Deserialize(Buffer::Iterator start)
{
    m_congestedDir = start.ReadU8();
    m_qlenBytes = start.ReadU32();
    return GetSerializedSize();
}

}; // namespace ns3
