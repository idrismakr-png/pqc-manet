import inet.common.INETDefs;
import inet.common.INETDefs;
import inet.common.packet.chunk.Chunk;
import inet.common.packet.Packet;
import inet.networklayer.common.L3Address;
namespace inet::aodv;
enum AodvControlPacketType
{
    RREQ = 1;
    RREP = 2;
    RERR = 3;
    RREPACK = 4;
    RREQ_IPv6 = 16;
    RREP_IPv6 = 17;
    RERR_IPv6 = 18;
    RREPACK_IPv6 = 19;
};
//
// Base packet for AODV Control Packets
//
class AodvControlPacket extends FieldsChunk
{
    AodvControlPacketType packetType = static_cast<AodvControlPacketType>(-1);
    // === PQC signature fields (added for this research) ===
    uint8_t signature[] @opaque;
    uint8_t publicKey[] @opaque;
    double signTimeUs = 0;
    double verifyTimeUs = 0;
}

//
// Represents an AODV Route Request
//
class Rreq extends AodvControlPacket
{
    bool joinFlag;
    bool repairFlag;
    bool gratuitousRREPFlag;
    bool destOnlyFlag;
    bool unknownSeqNumFlag;
    uint16_t reserved = 0;
    unsigned int hopCount;
    uint32_t rreqId;
    L3Address destAddr;
    uint32_t destSeqNum;
    L3Address originatorAddr;
    uint32_t originatorSeqNum;
}
//
// Represents an AODV Route Reply
//
class Rrep extends AodvControlPacket
{
    bool repairFlag;
    bool ackRequiredFlag;
    uint16_t reserved = 0;
    unsigned int prefixSize;
    unsigned int hopCount;
    L3Address destAddr;
    uint32_t destSeqNum;
    L3Address originatorAddr;
    simtime_t lifeTime;
}
//
// Helper struct to represent (L3Address, sequence number) pairs in a RERR message
//
struct UnreachableNode
{
    @packetData;
    L3Address addr;
    uint32_t seqNum;
};
//
// Represents an AODV Route Error
//
class Rerr extends AodvControlPacket
{
    bool noDeleteFlag;
    uint16_t reserved = 0;
    UnreachableNode unreachableNodes[];
}
//
// Represents an AODV Route Reply ACK
//
class RrepAck extends AodvControlPacket
{
    chunkLength = B(2);
    uint8_t reserved = 0;
}
//
// Internal timer for a Route Reply packet in Aodv module
//
message WaitForRrep
{
    L3Address destAddr;
    unsigned int lastTTL;
    bool fromInvalidEntry;
}
//
// Timer for delayed sending
//
message PacketHolderMessage
{
    Packet *ownedPacket @owned;
}
