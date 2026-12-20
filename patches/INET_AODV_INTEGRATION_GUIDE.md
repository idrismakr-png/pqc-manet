# INET 4.6.0 AODV research overlay

The repository contains a complete **reconstructed source overlay** for the dissertation's INET changes. It is based on the official INET Framework v4.6.0 AODV and energy-storage sources, with the research-specific changes layered on top. It is not claimed to be a byte-for-byte copy of the user's lost local INET fork.

## Files in the overlay

- AodvControlPackets.msg: adds the four documented fields to the base AODV control packet: signature[], publicKey[], signTimeUs, and verifyTimeUs.
- AodvControlPacketsSerializer.cc/.h: extends INET's custom packet serializer so signature and public-key arrays are actually encoded and restored on the wire. It appends only the signature and public-key bytes, matching Algorithm 3.1's chunk-length accounting. The receiver infers the split from ML-DSA-44 (2420-byte signature / 1312-byte key), ML-DSA-65 (3309 / 1952), or ECDSA secp256k1 (8–72-byte DER signature / 65-byte uncompressed key) encodings. signTimeUs and verifyTimeUs remain local instrumentation fields and are not transmitted.
- Aodv.ned: exposes cryptoAlgorithm and pqcEnabled parameters. Supported config names are ECDSA, Dilithium2 (ML-DSA-44), and Dilithium3 (ML-DSA-65).
- ISignatureScheme.h, ECDSAScheme.*, DilithiumScheme.*: wrapper interface and ECDSA-secp256k1 / liboqs ML-DSA implementations.
- Aodv.h and Aodv.cc: initialise a node-local key pair; serialize and sign outgoing RREQ/RREP/RERR; carry the signature and public key; verify incoming RREQ and RREP; collect routing and cryptographic counters; estimate crypto energy using the 100 mW CPU assumption.
- SimpleEpEnergyStorage.h/.cc: adds drainBy(double amountJoules), clamping at zero and rescheduling the energy-storage timer.
- The simulation INIs set `wlan[*].radio.energySourceModule = "^.^.energyStorage"`. INET's `Radio.ned` propagates that resolved absolute path to its `energyConsumer` submodule, ensuring every radio-state power draw is charged to its containing AODV node's energy storage.

## Signed payload fields

The canonical byte serialization follows the final dissertation's packet-field table:

| Packet | Included fields | Excluded mutable / non-protected fields |
|---|---|---|
| RREQ | packet type, RREQ ID, originator address and sequence number, destination address and sequence number | hopCount, IP TTL, MAC fields |
| RREP | packet type, destination address and sequence number, originator address, lifetime | hopCount, prefix size, MAC fields |
| RERR | packet type and all unreachable-address / sequence-number pairs | noDeleteFlag, MAC fields |

The RREQ/RREP receive handlers verify signatures and discard invalid messages. Outgoing RERR messages are signed, but incoming RERR verification is not enabled; this preserves the limitation stated in the dissertation. RREP-ACK messages are not signed. Forwarding behaviour is conditional. If an incoming RREQ is forwarded without changing any authenticated field, its existing signature and public-key extension are retained. If an intermediate node changes the authenticated `destSeqNum`, the implementation makes that change on a forwarding copy, clears the stale signature/public-key extension, and allows the normal outgoing send path to sign the updated copy with the forwarding node's key. This is hop-by-hop re-authentication of the modified RREQ state; it does not preserve the original source's end-to-end signature after that field has changed. The exact handling and its implications are recorded in the reconstruction notes. The byte length of the attached signature and public key is added to the control packet's chunk length, with no extra framing bytes, matching Algorithm 3.1. The custom `AodvControlPacketsSerializer` appends the signature followed by the public key; it infers their split from the fixed ML-DSA-44 (2420-byte signature / 1312-byte key), ML-DSA-65 (3309 / 1952), or ECDSA-secp256k1 DER signature (68–72 bytes) plus 65-byte uncompressed public-key encoding. The `signTimeUs` and `verifyTimeUs` fields are local instrumentation and are not sent over the air.

The public key is transported with each signed packet, but the receiver has no certificate/PKI trust anchor in this research scope. The RREP lifetime is encoded in milliseconds in the canonical signed payload, matching INET's on-wire AODV format. The serializer rejects incomplete, overlong or trailing PQC extension data. Signature verification proves consistency with the supplied public key, not a certified real-world sender identity.

## Build

Use the repository's pinned Ubuntu 24.04 provisioning workflow:

    bash scripts/provision_ubuntu_24_04.sh

The installer checks the INET v4.6.0 tag, copies all overlay files into the matching INET source locations, regenerates the makemake files and builds the shared INET library with the liboqs and OpenSSL include/library paths.

For a clean, already provisioned toolchain, apply and build manually:

    OMNETPP_ROOT="$HOME/omnetpp-6.3.0" \
    INET_ROOT="$HOME/inet-4.6.0" \
    OQS_ROOT="$HOME/.local/liboqs-0.11.0" \
    OPENSSL_ROOT_DIR="$HOME/.local/openssl-3.0.13" \
    bash scripts/apply_inet_research_patch.sh --build

Then run scripts/run_aodv_smoke.sh before launching the 512-run campaign.


## RREQ destination-sequence updates and signature replacement

INET AODV may raise an RREQ's `destSeqNum` from the forwarding node's route table. Because this field is included in the authenticated payload, retaining the previous signature after changing it causes the next hop's verification to fail. The reproduction branch handles this by making the change on a forwarding copy, removing the prior signature/public-key extension only when the value changes, and allowing the normal outgoing send path to sign the modified copy with the forwarding node's key. If the field is unchanged, the previous signature is retained.

This provides hop-by-hop re-authentication of the updated forwarding state; it does not preserve end-to-end origin authentication after a hop changes that state. Public-key authenticity/key-to-node binding remains outside this implementation's PKI scope. The correction changes signing counts, packet overhead, crypto energy and the security description compared with the submitted manuscript. Re-run the affected scenarios and revise the manuscript before treating new outputs as thesis reproduction results.
