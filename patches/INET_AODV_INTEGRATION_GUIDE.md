# INET AODV integration guide

This is a source overlay/reconstruction, not a complete INET fork. The latest dissertation publishes excerpts of its AODV edits, not every changed line of `Aodv.cc`, `Aodv.h`, `Aodv.ned`, or the energy-storage implementation. The original WSL session log also shows that those INET files were modified in place.

## Files represented here

- `AodvControlPackets.msg`: Appendix A.2 packet definitions with `signature[]`, `publicKey[]`, `signTimeUs`, and `verifyTimeUs`.
- `../src/ISignatureScheme.h`, `DilithiumScheme.*`, `ECDSAScheme.*`: common wrapper interface and crypto implementation reconstructed from the appendix declarations and archived terminal output.
- `../docs/appendix_A_AODV_sign_verify_excerpt.cc.txt`: signing/verification integration excerpt from the final dissertation.
- `../docs/appendix_A_energy_storage_drainBy_excerpt.cc.txt`: `SimpleEpEnergyStorage::drainBy()` excerpt.

## AODV source changes to integrate

1. Add `cryptoAlgorithm` and `pqcEnabled` parameters to AODV's NED declaration; the dissertation uses `ECDSA`, `Dilithium2`, and `Dilithium3` config tokens.
2. Add the corresponding members, a `std::unique_ptr<ISignatureScheme>`, the node's public-key byte vector, and per-node signing/verification counters to `Aodv.h`.
3. In AODV initialization, instantiate `ECDSAScheme` or `DilithiumScheme` according to `cryptoAlgorithm`, generate a key pair, and keep the public key.
4. Add deterministic serialization for RREQ/RREP/RERR. The archived source notes exclude mutable `hopCount`; RREQ includes request ID, source/destination sequence numbers and addresses; RREP includes destination sequence number and addresses; RERR includes unreachable address/sequence pairs.
5. Call `signOutgoingPacket()` at each outgoing RREQ/RREP/RERR construction/send path. It counts RREQ/RREP/RERR transmissions, avoids re-signing already signed packets, attaches the signature and public key, updates packet chunk length, accumulates timing and estimated crypto energy, then drains the local energy storage.
6. Verify incoming RREQ and RREP at the beginning of `handleRREQ()` and `handleRREP()` and drop invalid packets. The dissertation explicitly says incoming RERR verification is not implemented.
7. Record the `pqc.*` and `routing.*` scalars in `finish()`.
8. Add `drainBy(double amountJoules)` to `SimpleEpEnergyStorage` and clamp residual energy at zero, as shown in the Appendix A excerpt.

## Important security boundary

The public key carried in each packet is not itself proof of identity. The dissertation treats public-key authenticity/PKI binding as outside the implemented scope. Do not describe the model as providing certified sender identity unless that trust binding is separately implemented.

## Build wiring

The earlier project used include and link flags `-I/usr/local/include -L/usr/local/lib -loqs` and OpenSSL libraries for ECDSA. The precise OMNeT++ project makefile settings and all INET diffs were not fully present in the supplied final document. Integrate the wrapper `.cpp` files into the INET AODV target and verify the actual project makefile before building.
