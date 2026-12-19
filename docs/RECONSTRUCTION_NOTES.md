# Reconstruction notes and source of truth

## Source hierarchy

- **Primary**: the latest dissertation uploaded in this conversation (183 pages; December 2026 title page). This document includes the signed/unsigned baseline and supplementary 50 Mbps experiments.
- **Secondary**: the earlier pre-internal-seminar dissertation (170 pages), used only to identify the earlier state and avoid importing obsolete content.
- **Additional archived evidence**: a terminal-session text file from the prior WSL project session, which contains the high-bandwidth INI file, source snippets and the AODV changes observed in the former working tree.

## Experimental sets kept separate

1. Main authenticated experiment: 39 configs × 10 repetitions = 390 simulations; 2 Mbps channel; density, mobility and traffic-load scenarios.
2. Unsigned AODV baseline: 11 unique conditions × 10 repetitions = 110 simulations; unsigned authentication switch.
3. Supplementary high-bandwidth experiment: four configurations (ECDSA, ML-DSA-44, ML-DSA-65, unsigned) × three repetitions = 12 simulations; 50 Mbps channel, concurrent ICMP PingApp and UDP traffic.
4. Security tests: separate 24-case ML-DSA-44 verification test suite and synthetic negative-control program.

Never pool the 12 high-bandwidth simulations into the 390-run main statistical dataset.

## Important documentary inconsistencies / reconstruction assumptions

- The latest dissertation Appendix B contains `network = AODVNetwork`; an archived WSL run failed with “Network 'AODVNetwork' not found.” The same session then corrected it to `network = inet.examples.aodv.AODVNetwork`, which is the value used in this package.
- The latest dissertation consistently specifies OMNeT++ 6.3.0 and INET 4.6.0. The archived terminal log records an earlier 6.0.1 test session. This package targets the dissertation's final 6.3.0/4.6.0 environment.
- The high-bandwidth experiment is described in the latest dissertation's methods and Appendix D.3 as 4 configurations × 3 repetitions = 12 runs. A parameter table reports 9 despite listing four cryptographic configurations and three repetitions (which mathematically gives 12). The 12-run design is used here. The separate reported metric summary is preserved under `reference_results/`; it is not raw per-repetition data.
- Table 4.7 in the latest dissertation reports a 50 Mbps results summary for unsigned AODV, ECDSA, ML-DSA-44 and ML-DSA-65; those published aggregate values are preserved under `reference_results/`. They are not reconstructed from raw `.sca` files.
- The unsigned baseline is described as 11 conditions: Scenario A has four node-density levels, Scenario B has five mobility levels, and Scenario C has two traffic levels. The precise two traffic levels are not explicitly recoverable from Appendix C.5. This reconstruction provisionally uses 1 and 8 packets/s (the endpoints of the main traffic range), clearly labels those two configurations `PROVISIONAL`, and must be checked against original `.ini` files or raw outputs before a faithful rerun.
- The final dissertation's Appendix A includes excerpts, not complete INET source files. Complete original `Aodv.cc`, `Aodv.h`, `Aodv.ned`, and `SimpleEpEnergyStorage` diffs are not available in the supplied documents. This package therefore contains the cryptographic wrappers and packet definition, plus an explicit AODV integration guide; it does not claim to be a byte-for-byte recovery of the lost INET fork.
- The latest dissertation's Appendix D.2 section is a heading without the unsigned result rows in the uploaded DOCX. Do not synthesize those unsigned results.

## Validation status

- Configuration count/integrity checks are automated with `scripts/validate_project.py`.
- Python analysis scripts are syntax-checked and use explicit missing-value handling.
- Cryptographic C++ wrappers have not been compiled in this environment because the OMNeT++/INET/liboqs/OpenSSL build tree is not present here.
- A full simulation run has not been executed. The supplied raw result directories are intentionally empty; no synthetic `.sca` files or fabricated results are included.
