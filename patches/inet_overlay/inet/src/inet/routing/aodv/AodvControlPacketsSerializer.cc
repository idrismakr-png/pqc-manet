//
// Copyright (C) 2020 OpenSim Ltd.
//
// SPDX-License-Identifier: LGPL-3.0-or-later
//
// Modified for the PQC-MANET dissertation implementation.
//

//
// INET Framework v4.6.0 AODV serializer with research signature extension.
//
#include "inet/routing/aodv/AodvControlPacketsSerializer.h"

#include "inet/common/packet/serializer/ChunkSerializerRegistry.h"
#include "inet/routing/aodv/AodvControlPackets_m.h"

#include <limits>

namespace inet {
namespace aodv {

namespace {

B getPqcExtensionLength(const Ptr<const AodvControlPacket>& pkt)
{
    const auto signatureSize = pkt->getSignatureArraySize();
    const auto publicKeySize = pkt->getPublicKeyArraySize();
    if (signatureSize == 0 && publicKeySize == 0)
        return B(0);
    if (signatureSize == 0 || publicKeySize == 0)
        throw cRuntimeError("AODV PQC extension must contain both signature and public key");
    return B(signatureSize + publicKeySize);
}

void serializePqcExtension(MemoryOutputStream& stream, const Ptr<const AodvControlPacket>& pkt)
{
    const auto signatureSize = pkt->getSignatureArraySize();
    const auto publicKeySize = pkt->getPublicKeyArraySize();
    if (signatureSize == 0 && publicKeySize == 0)
        return;
    if (signatureSize == 0 || publicKeySize == 0)
        throw cRuntimeError("AODV PQC extension must contain both signature and public key");

    // The dissertation defines packet overhead as signature bytes + public-key
    // bytes, with no extra length fields. The receiver infers the split from
    // the supported scheme encodings: ML-DSA-44 (2420+1312), ML-DSA-65
    // (3309+1952), or ECDSA secp256k1 (DER signature 8..72 + 65-byte key).
    for (size_t i = 0; i < signatureSize; ++i)
        stream.writeByte(pkt->getSignature(i));
    for (size_t i = 0; i < publicKeySize; ++i)
        stream.writeByte(pkt->getPublicKey(i));
}

void deserializePqcExtension(MemoryInputStream& stream, const Ptr<AodvControlPacket>& pkt)
{
    const size_t extensionSize = static_cast<size_t>(stream.getRemainingLength().get<B>());
    if (extensionSize == 0)
        return; // Backwards-compatible unsigned AODV message.

    auto failAndSkipRemainder = [&]() {
        pkt->markIncorrect();
        stream.seek(stream.getLength());
    };

    size_t signatureSize = 0;
    size_t publicKeySize = 0;
    if (extensionSize == 2420 + 1312) {
        signatureSize = 2420; publicKeySize = 1312; // ML-DSA-44
    }
    else if (extensionSize == 3309 + 1952) {
        signatureSize = 3309; publicKeySize = 1952; // ML-DSA-65
    }
    else if (extensionSize >= 8 + 65 && extensionSize <= 72 + 65) {
        signatureSize = extensionSize - 65; publicKeySize = 65; // ECDSA DER + uncompressed key
    }
    else {
        failAndSkipRemainder();
        return;
    }

    pkt->setSignatureArraySize(signatureSize);
    for (size_t i = 0; i < signatureSize; ++i)
        pkt->setSignature(i, stream.readByte());

    pkt->setPublicKeyArraySize(publicKeySize);
    for (size_t i = 0; i < publicKeySize; ++i)
        pkt->setPublicKey(i, stream.readByte());

    // Match Algorithm 3.1: packet chunk length increases by the array sizes only.
    pkt->setChunkLength(pkt->getChunkLength() + B(signatureSize + publicKeySize));
}

} // namespace

Register_Serializer(AodvControlPacket, AodvControlPacketsSerializer);
Register_Serializer(Rreq, AodvControlPacketsSerializer);
Register_Serializer(Rrep, AodvControlPacketsSerializer);
Register_Serializer(Rerr, AodvControlPacketsSerializer);
Register_Serializer(RrepAck, AodvControlPacketsSerializer);

void AodvControlPacketsSerializer::serialize(MemoryOutputStream& stream, const Ptr<const Chunk>& chunk) const
{
    const auto& aodvControlPacket = staticPtrCast<const AodvControlPacket>(chunk);
    const B pqcLength = getPqcExtensionLength(aodvControlPacket);

    switch (aodvControlPacket->getPacketType()) {
        case RREQ: {
            const auto& aodvRreq = CHK(dynamicPtrCast<const Rreq>(chunk));
            stream.writeByte(aodvRreq->getPacketType());
            stream.writeBit(aodvRreq->getJoinFlag());
            stream.writeBit(aodvRreq->getRepairFlag());
            stream.writeBit(aodvRreq->getGratuitousRREPFlag());
            stream.writeBit(aodvRreq->getDestOnlyFlag());
            stream.writeBit(aodvRreq->getUnknownSeqNumFlag());
            stream.writeNBitsOfUint64Be(aodvRreq->getReserved(), 11);
            stream.writeByte(aodvRreq->getHopCount());
            stream.writeUint32Be(aodvRreq->getRreqId());
            stream.writeIpv4Address(aodvRreq->getDestAddr().toIpv4());
            stream.writeUint32Be(aodvRreq->getDestSeqNum());
            stream.writeIpv4Address(aodvRreq->getOriginatorAddr().toIpv4());
            stream.writeUint32Be(aodvRreq->getOriginatorSeqNum());
            ASSERT(aodvRreq->getChunkLength() == B(24) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RREQ_IPv6: {
            const auto& aodvRreq = CHK(dynamicPtrCast<const Rreq>(chunk));
            stream.writeByte(aodvRreq->getPacketType());
            stream.writeBit(aodvRreq->getJoinFlag());
            stream.writeBit(aodvRreq->getRepairFlag());
            stream.writeBit(aodvRreq->getGratuitousRREPFlag());
            stream.writeBit(aodvRreq->getDestOnlyFlag());
            stream.writeBit(aodvRreq->getUnknownSeqNumFlag());
            stream.writeNBitsOfUint64Be(aodvRreq->getReserved(), 11);
            stream.writeByte(aodvRreq->getHopCount());
            stream.writeUint32Be(aodvRreq->getRreqId());
            stream.writeUint32Be(aodvRreq->getDestSeqNum());
            stream.writeUint32Be(aodvRreq->getOriginatorSeqNum());
            stream.writeIpv6Address(aodvRreq->getDestAddr().toIpv6());
            stream.writeIpv6Address(aodvRreq->getOriginatorAddr().toIpv6());
            ASSERT(aodvRreq->getChunkLength() == B(48) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RREP: {
            const auto& aodvRrep = CHK(dynamicPtrCast<const Rrep>(chunk));
            stream.writeByte(aodvRrep->getPacketType());
            stream.writeBit(aodvRrep->getRepairFlag());
            stream.writeBit(aodvRrep->getAckRequiredFlag());
            stream.writeNBitsOfUint64Be(aodvRrep->getReserved(), 9);
            stream.writeNBitsOfUint64Be(aodvRrep->getPrefixSize(), 5);
            stream.writeByte(aodvRrep->getHopCount());
            stream.writeIpv4Address(aodvRrep->getDestAddr().toIpv4());
            stream.writeUint32Be(aodvRrep->getDestSeqNum());
            stream.writeIpv4Address(aodvRrep->getOriginatorAddr().toIpv4());
            stream.writeUint32Be(aodvRrep->getLifeTime().inUnit(SIMTIME_MS));
            ASSERT(aodvRrep->getChunkLength() == B(20) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RREP_IPv6: {
            const auto& aodvRrep = CHK(dynamicPtrCast<const Rrep>(chunk));
            stream.writeByte(aodvRrep->getPacketType());
            stream.writeBit(aodvRrep->getRepairFlag());
            stream.writeBit(aodvRrep->getAckRequiredFlag());
            stream.writeNBitsOfUint64Be(aodvRrep->getReserved(), 7);
            stream.writeNBitsOfUint64Be(aodvRrep->getPrefixSize(), 7);
            stream.writeByte(aodvRrep->getHopCount());
            stream.writeUint32Be(aodvRrep->getDestSeqNum());
            stream.writeIpv6Address(aodvRrep->getDestAddr().toIpv6());
            stream.writeIpv6Address(aodvRrep->getOriginatorAddr().toIpv6());
            stream.writeUint32Be(aodvRrep->getLifeTime().inUnit(SIMTIME_MS));
            ASSERT(aodvRrep->getChunkLength() == B(44) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RERR: {
            const auto& aodvRerr = CHK(dynamicPtrCast<const Rerr>(chunk));
            stream.writeByte(aodvRerr->getPacketType());
            stream.writeBit(aodvRerr->getNoDeleteFlag());
            stream.writeNBitsOfUint64Be(aodvRerr->getReserved(), 15);
            if (aodvRerr->getUnreachableNodesArraySize() == 0)
                throw cRuntimeError("Cannot serialize AODV RERR: DestCount must be at least 1.");
            stream.writeByte(aodvRerr->getUnreachableNodesArraySize());
            for (uint8_t index = 0; index < aodvRerr->getUnreachableNodesArraySize(); ++index) {
                const auto& node = aodvRerr->getUnreachableNodes(aodvRerr->getUnreachableNodesArraySize() - (index + 1));
                stream.writeIpv4Address(node.addr.toIpv4());
                stream.writeUint32Be(node.seqNum);
            }
            ASSERT(aodvRerr->getChunkLength() == B(4 + aodvRerr->getUnreachableNodesArraySize() * 8) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RERR_IPv6: {
            const auto& aodvRerr = CHK(dynamicPtrCast<const Rerr>(chunk));
            stream.writeByte(aodvRerr->getPacketType());
            stream.writeBit(aodvRerr->getNoDeleteFlag());
            stream.writeNBitsOfUint64Be(aodvRerr->getReserved(), 15);
            if (aodvRerr->getUnreachableNodesArraySize() == 0)
                throw cRuntimeError("Cannot serialize AODV RERR: DestCount must be at least 1.");
            stream.writeByte(aodvRerr->getUnreachableNodesArraySize());
            for (uint8_t index = 0; index < aodvRerr->getUnreachableNodesArraySize(); ++index) {
                const auto& node = aodvRerr->getUnreachableNodes(aodvRerr->getUnreachableNodesArraySize() - (index + 1));
                stream.writeUint32Be(node.seqNum);
                stream.writeIpv6Address(node.addr.toIpv6());
            }
            ASSERT(aodvRerr->getChunkLength() == B(4 + aodvRerr->getUnreachableNodesArraySize() * (4 + 16)) + pqcLength);
            serializePqcExtension(stream, aodvControlPacket);
            break;
        }
        case RREPACK:
        case RREPACK_IPv6: {
            const auto& aodvRrepAck = CHK(dynamicPtrCast<const RrepAck>(chunk));
            stream.writeByte(aodvRrepAck->getPacketType());
            stream.writeByte(aodvRrepAck->getReserved());
            ASSERT(aodvRrepAck->getChunkLength() == B(2));
            break;
        }
        default:
            throw cRuntimeError("Cannot serialize AODV control packet: type %d not supported.", aodvControlPacket->getPacketType());
    }
}

const Ptr<Chunk> AodvControlPacketsSerializer::deserialize(MemoryInputStream& stream) const
{
    auto aodvControlPacket = makeShared<AodvControlPacket>();
    AodvControlPacketType packetType = static_cast<AodvControlPacketType>(stream.readByte());
    switch (packetType) {
        case RREQ: {
            auto aodvRreq = makeShared<Rreq>();
            aodvRreq->setPacketType(packetType);
            aodvRreq->setJoinFlag(stream.readBit());
            aodvRreq->setRepairFlag(stream.readBit());
            aodvRreq->setGratuitousRREPFlag(stream.readBit());
            aodvRreq->setDestOnlyFlag(stream.readBit());
            aodvRreq->setUnknownSeqNumFlag(stream.readBit());
            aodvRreq->setReserved(stream.readNBitsToUint64Be(11));
            aodvRreq->setHopCount(stream.readByte());
            aodvRreq->setRreqId(stream.readUint32Be());
            aodvRreq->setDestAddr(L3Address(stream.readIpv4Address()));
            aodvRreq->setDestSeqNum(stream.readUint32Be());
            aodvRreq->setOriginatorAddr(L3Address(stream.readIpv4Address()));
            aodvRreq->setOriginatorSeqNum(stream.readUint32Be());
            aodvRreq->setChunkLength(B(24));
            deserializePqcExtension(stream, aodvRreq);
            return aodvRreq;
        }
        case RREQ_IPv6: {
            auto aodvRreq = makeShared<Rreq>();
            aodvRreq->setPacketType(packetType);
            aodvRreq->setJoinFlag(stream.readBit());
            aodvRreq->setRepairFlag(stream.readBit());
            aodvRreq->setGratuitousRREPFlag(stream.readBit());
            aodvRreq->setDestOnlyFlag(stream.readBit());
            aodvRreq->setUnknownSeqNumFlag(stream.readBit());
            aodvRreq->setReserved(stream.readNBitsToUint64Be(11));
            aodvRreq->setHopCount(stream.readByte());
            aodvRreq->setRreqId(stream.readUint32Be());
            aodvRreq->setDestSeqNum(stream.readUint32Be());
            aodvRreq->setOriginatorSeqNum(stream.readUint32Be());
            aodvRreq->setDestAddr(L3Address(stream.readIpv6Address()));
            aodvRreq->setOriginatorAddr(L3Address(stream.readIpv6Address()));
            aodvRreq->setChunkLength(B(48));
            deserializePqcExtension(stream, aodvRreq);
            return aodvRreq;
        }
        case RREP: {
            auto aodvRrep = makeShared<Rrep>();
            aodvRrep->setPacketType(packetType);
            aodvRrep->setRepairFlag(stream.readBit());
            aodvRrep->setAckRequiredFlag(stream.readBit());
            aodvRrep->setReserved(stream.readNBitsToUint64Be(9));
            aodvRrep->setPrefixSize(stream.readNBitsToUint64Be(5));
            aodvRrep->setHopCount(stream.readByte());
            aodvRrep->setDestAddr(L3Address(stream.readIpv4Address()));
            aodvRrep->setDestSeqNum(stream.readUint32Be());
            aodvRrep->setOriginatorAddr(L3Address(stream.readIpv4Address()));
            aodvRrep->setLifeTime(SimTime(stream.readUint32Be(), SIMTIME_MS));
            aodvRrep->setChunkLength(B(20));
            deserializePqcExtension(stream, aodvRrep);
            return aodvRrep;
        }
        case RREP_IPv6: {
            auto aodvRrep = makeShared<Rrep>();
            aodvRrep->setPacketType(packetType);
            aodvRrep->setRepairFlag(stream.readBit());
            aodvRrep->setAckRequiredFlag(stream.readBit());
            aodvRrep->setReserved(stream.readNBitsToUint64Be(7));
            aodvRrep->setPrefixSize(stream.readNBitsToUint64Be(7));
            aodvRrep->setHopCount(stream.readByte());
            aodvRrep->setDestSeqNum(stream.readUint32Be());
            aodvRrep->setDestAddr(L3Address(stream.readIpv6Address()));
            aodvRrep->setOriginatorAddr(L3Address(stream.readIpv6Address()));
            aodvRrep->setLifeTime(SimTime(stream.readUint32Be(), SIMTIME_MS));
            aodvRrep->setChunkLength(B(44));
            deserializePqcExtension(stream, aodvRrep);
            return aodvRrep;
        }
        case RERR: {
            auto aodvRerr = makeShared<Rerr>();
            aodvRerr->setPacketType(packetType);
            aodvRerr->setNoDeleteFlag(stream.readBit());
            aodvRerr->setReserved(stream.readNBitsToUint64Be(15));
            aodvRerr->setUnreachableNodesArraySize(stream.readByte());
            if (aodvRerr->getUnreachableNodesArraySize() == 0)
                aodvRerr->markIncorrect();
            UnreachableNode node = UnreachableNode();
            for (uint8_t index = 0; index < aodvRerr->getUnreachableNodesArraySize(); ++index) {
                node.addr = L3Address(stream.readIpv4Address());
                node.seqNum = stream.readUint32Be();
                aodvRerr->setUnreachableNodes(aodvRerr->getUnreachableNodesArraySize() - (index + 1), node);
            }
            aodvRerr->setChunkLength(B(4 + aodvRerr->getUnreachableNodesArraySize() * 8));
            deserializePqcExtension(stream, aodvRerr);
            return aodvRerr;
        }
        case RERR_IPv6: {
            auto aodvRerr = makeShared<Rerr>();
            aodvRerr->setPacketType(packetType);
            aodvRerr->setNoDeleteFlag(stream.readBit());
            aodvRerr->setReserved(stream.readNBitsToUint64Be(15));
            aodvRerr->setUnreachableNodesArraySize(stream.readByte());
            if (aodvRerr->getUnreachableNodesArraySize() == 0)
                aodvRerr->markIncorrect();
            UnreachableNode node = UnreachableNode();
            for (uint8_t index = 0; index < aodvRerr->getUnreachableNodesArraySize(); ++index) {
                node.seqNum = stream.readUint32Be();
                node.addr = L3Address(stream.readIpv6Address());
                aodvRerr->setUnreachableNodes(aodvRerr->getUnreachableNodesArraySize() - (index + 1), node);
            }
            aodvRerr->setChunkLength(B(4 + aodvRerr->getUnreachableNodesArraySize() * (4 + 16)));
            deserializePqcExtension(stream, aodvRerr);
            return aodvRerr;
        }
        case RREPACK:
        case RREPACK_IPv6: {
            auto aodvRrepAck = makeShared<RrepAck>();
            aodvRrepAck->setPacketType(packetType);
            aodvRrepAck->setReserved(stream.readByte());
            return aodvRrepAck;
        }
        default:
            aodvControlPacket->setChunkLength(B(1));
            aodvControlPacket->markIncorrect();
            return aodvControlPacket;
    }
}

} // namespace aodv
} // namespace inet
