# PQC-MANET experimental project: reconstructed from latest dissertation

This repository contains a reproducible reconstruction of the dissertation experiment: a version-pinned INET 4.6.0 AODV source overlay, the ECDSA and ML-DSA wrappers, an extended AODV control-packet wire serializer, all three experiment configuration sets, per-repetition result extraction, statistical analysis, figures and the Appendix E verification programs.

This is a reconstruction of the lost WSL working tree, not a recovered byte-for-byte copy of the previous filesystem. No raw simulation output is represented as newly generated until the campaign has actually run.

## Full workload

| Experiment | Conditions/configurations | Repetitions | Total runs |
|---|---:|---:|---:|
| Main authenticated AODV (2 Mbps) | 39 algorithm/configuration combinations | 10 | 390 |
| Unsigned AODV baseline | 11 distinct physical conditions | 10 | 110 |
| Supplementary multi-traffic AODV (50 Mbps) | 4 configurations | 3 | 12 |
| Appendix E verification | 24 ML-DSA-44 cases + 24 synthetic-control cases | standalone | — |

The total network-simulation campaign is **512 runs**. The 50 Mbps campaign remains a separate dataset and is not pooled with the 390-run statistical analysis.

The unsigned 11-condition matrix follows the conditions tabulated in the dissertation's Appendix D.2: four density levels, four non-reference mobility levels (0, 5, 15 and 20 m/s), and three traffic levels (1, 2 and 8 packets/s). Table 3.10's printed scenario counts differ from that 11-row result table; see docs/RECONSTRUCTION_NOTES.md.

The automated Linux runner builds the required headless OMNeT++ Cmdenv runtime rather than the unused GUI/Scave/sample applications. It retains the exact OMNeT++ 6.3.0 version and builds the NED/message tools, simulation kernel, environment and Cmdenv runtime required by INET AODV. The source experiment and run settings are not modified by this build profile.

## Pinned software

- OMNeT++ 6.3.0
- INET Framework 4.6.0
- liboqs 0.11.0
- OpenSSL 3.0.13
- Ubuntu 24.04 LTS (host environment selected for this reconstruction)

## Build the laboratory

On a clean Ubuntu 24.04 WSL2 distribution, or in a GitHub Codespace created from .devcontainer/devcontainer.json:

    bash scripts/provision_ubuntu_24_04.sh

The installer builds the pinned dependencies, checks the published archive SHA-256 values, clones INET v4.6.0, applies patches/inet_overlay/, and compiles the research-modified INET target. Defaults are:

- OMNeT++: $HOME/omnetpp-6.3.0
- INET: $HOME/inet-4.6.0
- OpenSSL: $HOME/.local/openssl-3.0.13
- liboqs: $HOME/.local/liboqs-0.11.0

Check the environment and validate the matrix:

    source scripts/activate_lab.sh
    bash scripts/check_environment.sh
    python3 scripts/validate_project.py

## Smoke test before the full campaign

    bash scripts/run_aodv_smoke.sh

The smoke run checks the ECDSA, ML-DSA-44 and ML-DSA-65 wrappers; runs the 24-case genuine-verifier test and the synthetic negative control; and executes representative signed, unsigned and 50 Mbps AODV configurations.

## Reproduce the full thesis experiment

    bash scripts/run_full_thesis_experiment.sh

The runner executes the 390 authenticated, 110 unsigned and 12 high-bandwidth network runs, resumes only repetitions with a non-empty scalar file and a normally completed log, validates all 512 outputs, and then regenerates the data tables and figures. Each repetition is kept in its own .sca file and corresponding .log.

For a single subset, the individual runners accept an optional configuration and repetition, for example:

    bash scripts/run_main_authenticated.sh ScenarioA_50_Dilithium2 1
    bash scripts/run_unsigned_aodv.sh Unsigned_ScenarioB_15 1
    bash scripts/run_high_bandwidth_50mbps.sh HighBW50_MLDSA44 2

## Analysis outputs

The full runner produces:

- results/analysis/main_per_repetition.csv — the 390-row signed dataset.
- results/analysis/per_configuration_summary.csv — 39 configuration means, sample SDs and 95% CIs.
- results/analysis/overall_algorithm_summary.csv — the three algorithm summaries across 13 matched configurations.
- results/analysis/paired_t_tests.csv — the three paired algorithm comparisons (n = 13).
- results/analysis/unsigned_per_repetition.csv and unsigned_configuration_summary.csv — the separate 110-run unsigned baseline.
- results/analysis/signed_vs_unsigned_comparison.csv — matched signed/unsigned comparisons; shared reference conditions map back to the single unsigned 50-node row.
- results/analysis/crypto_energy_by_repetition.csv — Appendix C.4 energy reconciliation using 100 mW CPU power.
- results/analysis/figures/ — regenerated principal figures.
- results/high_bandwidth_50mbps/analysis/ — 12 per-repetition rows and the supplementary four-algorithm summary.
- results/high_bandwidth_50mbps/analysis/fresh_vs_archived_udp_pdr.csv — post-analysis comparison of the new UDP PDR means with archived reference values.

For the 50 Mbps case, PDR and payload throughput are explicitly extracted from the UDP BasicApp/UdpSink flow; UDP throughput is normalised over its active 290-second interval (5–295 s), and RTT remains a PingApp measure. Routing overhead is normalised by delivered UDP packets. This dataset is labelled separately so its UDP metrics are not confused with the main 56-byte PingApp measurements.

## Regenerated Chapter Four figures

After the 512-run campaign and its output audit pass, `scripts/regenerate_main_figures.py` rebuilds 21 data-driven figures from the fresh analysis outputs:

- Appendix C.3: 11 figures (`fig1` through `fig8`, plus the three security/PDR, Pareto and multi-metric trade-off plots).
- Chapter Four: Figures 4.8–4.14 (four-scheme density, traffic and mobility comparisons), Figure 4.15 (the separate 50 Mbps experiment), Figure 4.16 (the Appendix E verifier comparison), and Figure 4.17 (the checked-prefix/tamper-position plot derived from Appendix E.2).

The unsigned reference conditions for 10 m/s mobility and 4 packets/s traffic reuse the single 50-node unsigned reference condition; they are not counted as new unsigned simulations. Unsigned results remain separate from the signed paired statistical analysis.

The Chapter Four literature-comparison figures 4.18 and 4.19 are also not regenerated from simulation results. Appendix C.3 independently uses filenames containing `fig4_18` and `fig4_19`; these are retained as written in the appendix despite the List-of-Figures numbering conflict. See `docs/RECONSTRUCTION_NOTES.md`.

The figure regression test uses synthetic data only to verify code paths, filenames and table exports. Synthetic fixtures are never used as simulation results or fed into thesis analysis.

## What is reconstructed versus recovered

The dissertation publishes excerpts rather than a complete modified INET source tree. The INET overlay here is reconstructed against the official v4.6.0 source and implements the manuscript's packet fields, signed-field serialization, signing/verification hooks and the 100 mW cryptographic-energy debit. It is not represented as the user's exact lost local diff. The unsigned baseline matrix follows the final Appendix D.2 condition rows; the conflicting printed count in Table 3.10 is documented rather than concealed.

The reference_results/ CSV files preserve reported dissertation summary values for comparison only. They are not raw data and are never fed into the newly generated statistical analysis.

See docs/RECONSTRUCTION_NOTES.md and patches/INET_AODV_INTEGRATION_GUIDE.md for the assumptions and implementation boundaries.
