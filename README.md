# PQC-MANET Research Lab

Reproducible OMNeT++/INET experiments for post-quantum authenticated AODV routing in mobile ad hoc networks.

This repository reconstructs the experimental environment described in the latest MPhil dissertation. It keeps the historical toolchain versions pinned:

- OMNeT++ 6.3.0
- INET 4.6.0
- liboqs 0.11.0
- OpenSSL 3.0.13

## Initial bootstrap

The first repository commit includes a compressed source bundle while GitHub Actions expands it into the normal project directory tree. After the expansion workflow completes, the complete project, experiment definitions, source wrappers, analysis scripts, documentation, and environment provisioning scripts will be available directly in this repository.

## Environment

The lab targets Ubuntu 24.04 LTS under WSL2 or GitHub Codespaces. Ubuntu 24.04 is the selected host baseline; the dissertation specifies the four software versions above but does not state an Ubuntu release.

See [docs/ENVIRONMENT_SETUP.md](docs/ENVIRONMENT_SETUP.md) after the source bundle has been expanded.

## Experiment groups

- Main authenticated AODV study: 39 configurations × 10 repetitions = 390 runs.
- Unsigned AODV baseline: 11 conditions × 10 repetitions = 110 runs.
- Supplementary 50 Mbps experiment: four configurations × three repetitions = 12 runs.

The unsigned-baseline traffic-rate details are flagged in the reconstruction notes where the manuscript does not unambiguously specify them. The source bundle is a reconstruction, not a recovered byte-for-byte copy of the lost WSL project. A full build against modified INET AODV and energy-storage code is still required before the simulation runners can be considered validated.

## Research scope

The simulated protocol is AODV. ECDSA-secp256k1 is the classical baseline; ML-DSA-44 and ML-DSA-65 are the post-quantum alternatives. RREQ, RREP, and RERR signing is represented in the implementation notes; the dissertation records incoming RREQ/RREP verification and a limitation around incoming RERR verification.

## Safety and reproducibility

The pinned OpenSSL and liboqs versions are retained for historical reproducibility, not production use. Keep this research toolchain isolated from production systems. Simulation result files are not committed by default; retain raw outputs and generated analysis separately.
