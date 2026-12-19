# Version distinction

- `simulations/scenarios.ini` is reconstructed from the latest dissertation's Appendix B, not the earlier pre-internal-seminar document.
- The 110-run unsigned AODV baseline and the separate 12-run high-bandwidth experiment belong to the latest version and are included as separate datasets.
- Legacy parameter aliases `Dilithium2` and `Dilithium3` are retained in OMNeT++ config sections for compatibility with the recorded wrapper; analysis labels them ML-DSA-44 and ML-DSA-65.


## 2026-12-19 — Reproducible lab environment

- Added Ubuntu 24.04 LTS WSL2/Codespaces provisioning scripts.
- Pinned OMNeT++ 6.3.0, INET 4.6.0, liboqs 0.11.0 and OpenSSL 3.0.13 to match the latest dissertation.
- Added a Codespaces devcontainer and GitHub Actions static validation workflow.
- Added environment activation/health-check scripts and setup documentation.
- Corrected Bash positional-parameter expansion in the three experiment runners.
- INET is installed outside the research checkout to avoid a nested third-party Git repository.
