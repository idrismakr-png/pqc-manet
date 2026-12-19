# Reproducible laboratory environment

## Exact versions from the latest dissertation

| Component | Pinned version | Role |
|---|---:|---|
| Ubuntu host | 24.04 LTS (environment choice) | WSL2 / Codespaces host |
| OMNeT++ | 6.3.0 | Discrete-event simulator |
| INET | 4.6.0 (`v4.6.0`) | MANET, wireless, mobility, energy and AODV models |
| liboqs | 0.11.0 | ML-DSA-44 / ML-DSA-65 |
| OpenSSL | 3.0.13 | ECDSA-secp256k1 |

The dissertation specifies OMNeT++ 6.3.0, INET 4.6.0, liboqs 0.11.0 and OpenSSL 3.0.13. It does **not** identify the Ubuntu release. Ubuntu 24.04 LTS is selected as the reproducible host baseline because current OMNeT++ installation documentation lists it as supported.

## Option A — WSL2 Ubuntu (recommended for the original lab workflow)

1. Create or use an Ubuntu 24.04 WSL2 distribution. Keep the project in the Linux filesystem (for example `~/pqc-manet`), not under `/mnt/c`, for build performance.
2. Clone the dedicated GitHub repository into `~/pqc-manet`.
3. From the project root run:

   ```bash
   chmod +x scripts/*.sh
   JOBS=4 bash scripts/provision_ubuntu_24_04.sh
   source scripts/activate_lab.sh
   ./scripts/check_environment.sh
   ```

The provisioning script installs build dependencies, privately builds OpenSSL 3.0.13, builds liboqs 0.11.0 against that OpenSSL, downloads and checksum-verifies the official OMNeT++ 6.3.0 Linux archive, installs/builds OMNeT++, clones INET tag `v4.6.0` into `$HOME/inet-4.6.0` (outside the research repository), and builds INET in release mode.

For a full WSL GUI/IDE setup, leave `OMNETPP_HEADLESS` unset. The cloud Codespaces setup uses `OMNETPP_HEADLESS=1` because its intended workflow is command-line simulation and analysis.

## Option B — GitHub Codespaces

The `.devcontainer/devcontainer.json` file defines an Ubuntu 24.04 Codespaces environment. In the new `pqc-manet` repository choose **Code → Codespaces → Create codespace on main**. The first creation runs the same version-pinned provisioning script in headless mode. The configuration requests 4 CPUs, 16 GB RAM and 64 GB storage where the account/plan allows it.

Codespaces availability, machine sizes and free quotas depend on the GitHub account. The devcontainer definition is ready, but a Codespace itself must be created from GitHub's interface; the connected GitHub actions available in this session cannot create or start one.

## What GitHub Actions does

`.github/workflows/lab-validation.yml` validates the configuration matrix, shell scripts and Python analysis code on pushes and pull requests. It does not run the full 390 + 110 + 12 simulations. Full simulation batches are intentionally launched from the persistent WSL/Codespaces lab, not on every CI push, because they are compute- and storage-intensive.

## Important compatibility boundary

The installer builds **upstream INET 4.6.0** first. The dissertation's research version additionally modified INET's AODV code, AODV packet message definition and `SimpleEpEnergyStorage`. The latest dissertation contains selected excerpts rather than a complete fork/diff. Those research modifications are documented in `patches/INET_AODV_INTEGRATION_GUIDE.md` and must be completed and compiled before the scenario runners are expected to work. Provisioning the toolchain alone does not reproduce the changed AODV model.

## Reproducing old library versions safely

liboqs 0.11.0 and OpenSSL 3.0.13 are pinned for historical reproducibility only. They are not recommended for new production systems. The current liboqs security policy supports only its recent releases and discourages versions before 0.12.0 because of a known vulnerability in HQC; this dissertation lab uses ML-DSA-44/65, not HQC. Keep this historical toolchain isolated from production services and do not reuse it as a general-purpose security stack.
