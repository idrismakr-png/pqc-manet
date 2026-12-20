# Reconstruction notes and source of truth

## Source hierarchy

- **Primary**: the latest December 2026 dissertation uploaded in this conversation (183 pages). It governs the experiment matrix, AODV signed fields, energy model, high-bandwidth scenario, metrics and verification tests.
- **Secondary**: earlier dissertation versions, used only to identify changes between drafts.
- **Additional archived evidence**: terminal-session captures from the lost WSL project, used for the fully qualified AODV network path, previous source edits and the supplementary 50 Mbps execution records.

## Runtime build profile

- The pinned simulator version remains OMNeT++ 6.3.0. The automated runner configures a headless release build for Cmdenv, which is the execution environment used by the thesis simulations.
- It builds OMNeT++ utilities, common, NED/message tooling, simulation kernel, environment and Cmdenv (BASE=common nedxml sim envir cmdenv utils). It omits GUI/Qtenv, visualization, Scave, eventlog and upstream demonstration samples; those are not used to execute or analyse the thesis runs. The repository's own Python scalar parser reads the generated .sca files.
- INET 4.6.0, the dissertation AODV overlay, liboqs and OpenSSL are still built and linked. This changes only which unused OMNeT++ development components are compiled; it does not change simulation source, protocol behaviour, parameters or metrics.

## Experiment sets

1. **Main authenticated AODV** — 39 configurations × 10 repetitions = 390 runs, 2 Mbps channel. The 39 combinations are 4 density levels × 3 algorithms, 5 mobility levels × 3 algorithms, and 4 traffic levels × 3 algorithms. The common reference physical condition is intentionally represented in each scenario-level group.
2. **Unsigned AODV baseline** — 11 unique physical conditions × 10 repetitions = 110 runs.
3. **Supplementary high-bandwidth AODV** — ECDSA, ML-DSA-44, ML-DSA-65 and unsigned AODV × 3 repetitions = 12 runs, 50 Mbps channel and concurrent PingApp + UDP traffic.
4. **Security validation** — 24 standalone ML-DSA-44 verifier cases and 24 synthetic negative-control cases.

Never pool the 12 high-bandwidth simulations into the 390-run main statistical dataset.

## Documentary inconsistencies and decisions

- The AODV example's NED package is inet.examples.aodv. An archived session first tried network = AODVNetwork, which failed with “Network 'AODVNetwork' not found”; the session then succeeded with network = inet.examples.aodv.AODVNetwork. The fully qualified form is used throughout.
- **RREQ destination-sequence mutation versus signature scope (corrected in the reproduction branch)**: Table 3.3 and the canonical serializer include RREQ `destSeqNum` in the signed payload, while standard AODV may raise that field from an intermediate node's route table before forwarding. The initial reconstruction changed the field but retained the original signature, so the next hop correctly rejected the modified packet. The reproduction branch now changes only a forwarding copy; when the authenticated destination sequence number actually changes, it removes the prior signature/public-key extension and lets `sendAODVPacket()` sign the updated copy using the forwarding node's key. The next hop therefore verifies the current forwarded value rather than a stale signature. If the field does not change, the existing signature is retained. This is hop-by-hop re-authentication of the mutable forwarding state, not an end-to-end origin signature after a forwarding node changes that state. Public-key authenticity/key-to-node binding remains outside the implemented PKI scope, so this must not be described as protection against a malicious authenticated forwarder. This correction changes signing counts, cryptographic energy, packet overhead and the precise security model relative to the submitted manuscript. The submitted manuscript remains a separate, frozen examination document and is not modified by this repository work. Accordingly, this reconstructed branch should be presented as a technical research-lab companion, not as proof that newly generated outputs reproduce the manuscript's reported aggregates or as an amendment to its security description.
- The final dissertation specifies OMNeT++ 6.3.0 and INET 4.6.0. An older archived terminal log reports OMNeT++ 6.0.1; that was an earlier test environment, not the final thesis target.
- **Unsigned condition count**: Table 3.10 prints A4 + B5 + C2 = 11. Appendix D.2's actual unsigned result rows comprise A4 (25/50/75/100 nodes), B4 (0/5/15/20 m/s), and C3 (1/2/8 packets/s) = 11. The latter aligns with the reported condition rows and the 11-run total, and is used in simulations/unsigned_aodv.ini. The 10 m/s mobility and 4 packets/s traffic reference points are already covered by the 50-node density condition.
- **High-bandwidth run count**: the methods and Appendix D.3 define four configurations × three repetitions = 12. A table contains an inconsistent “9 runs” statement by counting the three signed algorithms but excluding the unsigned baseline; this reconstruction uses the four-configuration, 12-run design.
- **High-bandwidth measurement sources**: the archived scalar files show PingApp at AODVNetwork.host[0].app[0], UDP BasicApp at AODVNetwork.host[1].app[0], and UdpSink at AODVNetwork.host[49].app[0]. Therefore the high-bandwidth parser records UDP PDR and UDP payload throughput separately, while retaining PingApp RTT as the latency measure. UDP throughput is normalised over its 290-second active interval (5–295 s), and routing overhead is divided by successfully delivered UDP packets. The main experiment continues to use the 56-byte PingApp-derived PDR/throughput.
- The manuscript's Appendix A shows code excerpts, not a complete INET fork. The overlay is therefore a reconstruction against the clean INET v4.6.0 source, not a byte-for-byte recovery of the lost WSL modifications. Because INET 4.6.0 uses a custom `AodvControlPacketsSerializer`, the overlay also extends that serializer. To match Algorithm 3.1, it appends only signature and public-key bytes, without extra framing; the receiver infers the split from ML-DSA fixed sizes or the ECDSA DER signature and uncompressed secp256k1 public-key lengths. Sign/verify timing fields remain local to the node.
- The public key is carried in each packet. That does not establish identity authenticity; PKI/key trust binding remains outside the implemented scope described by the dissertation.
- RREQ, RREP and RERR are signed; RREQ and RREP are verified at receivers. Incoming RERR verification remains unimplemented as recorded in the dissertation. RREP-ACK is not signed. Mutable hopCount and TTL fields are excluded from the canonical signed payload.
- Reported aggregate tables under reference_results/ are preserved for audit/comparison only. They are not raw .sca files and are not injected into the fresh analysis.

## Chapter Four figure regeneration boundaries

- Appendix C.3's `regenerate_all.py` defines 11 figures. The repository reproduces those filenames and plot definitions from the fresh 390-run data; its `fig4_18_tradeoff_pdr.png` and `fig4_19_pareto_pdr_delay.png` filenames coexist with different Figure 4.18 and 4.19 captions in the List of Figures. This is a manuscript-internal numbering conflict; the Appendix C.3 filenames are retained rather than silently renumbered.
- Chapter Four Figures 4.8 and 4.9 are regenerated as five-panel, four-scheme comparisons. Figure 4.9's chapter text calls the traffic plot “Scenario B”, while the INI and methods matrix place traffic under Scenario C; the plot retains the chapter title and maps to the Scenario C traffic configurations.
- Chapter Four Figures 4.10-4.14 are regenerated from the five mobility levels using the separate signed and unsigned 95% confidence-interval summaries. The unsigned 10 m/s mobility and 4 packet/s traffic reference is mapped to the one unique ScenarioA_50 baseline row, not counted as an extra unsigned simulation.
- Chapter Four Figure 4.15 is regenerated separately from the 50 Mbps summary CSV (four configurations, three repetitions) and keeps its five metrics out of the main 390-run data.
- Chapter Four Figure 4.16 is regenerated from the genuine-verifier and synthetic-control Appendix E result CSVs (24 cases each).
- Chapter Four Figure 4.17 is regenerated from the eight Appendix E.2 byte operations: S5a (last byte), S5b (512-byte extension), S6b (size−10), T3 (middle byte), T4/T5/T6 (10/25/50% truncation boundaries), and T9 (zero-padding boundary). Coordinates are derived from the exact 2,420-byte signature operations in the checked-in Appendix E.2 source; the 1,210-byte checked-prefix boundary is shown explicitly.
- Chapter Four Figures 4.18 and 4.19 compare the study with external literature. They remain source illustrations in the submitted dissertation; they are not regenerated from simulated outputs or substituted with invented benchmark data.

## Reproduction status

The repository includes the INET source overlay, an installer that applies it before compiling INET, smoke and complete-campaign runners, the 24-case security programs, extraction, aggregation, energy reconciliation, baseline comparison and figure generation.

A full execution is only considered complete after scripts/verify_campaign_outputs.py confirms 390 + 110 + 12 scalar files and normally completed logs. Until that check passes on an OMNeT++ 6.3.0 / INET 4.6.0 runtime, no newly reproduced simulation result should be claimed. The current chat environment does not itself expose an Ubuntu/OMNeT++ simulator runtime; GitHub Actions and WSL/Codespaces provide the execution environment.
