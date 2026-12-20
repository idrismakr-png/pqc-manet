# PQC-MANET Research Lab

**Post-quantum digital signatures for secure AODV routing in mobile ad hoc networks**

This repository is the research-software companion to an MPhil project on an energy-aware post-quantum digital-signature framework for secure routing in Mobile Ad Hoc Networks (MANETs). It brings together the reconstructed INET/AODV integration, cryptographic wrappers, simulation configurations, analysis utilities, security-test programs and a pinned build environment.

It is intended to let a research supervisor or technical reviewer inspect the implementation approach and supporting engineering work. It is not a replacement for, or amendment to, the MPhil manuscript already submitted for external examination.

## Research objective and scope

The laboratory investigates the integration and evaluation of digital signatures in AODV routing-control traffic, comparing a classical ECDSA baseline with post-quantum ML-DSA schemes.

| Scheme | Repository configuration label | Role |
|---|---|---|
| ECDSA over secp256k1 | ECDSA | Classical comparison baseline |
| ML-DSA-44 | Dilithium2 | Post-quantum signature option |
| ML-DSA-65 | Dilithium3 | Higher-security post-quantum signature option |

The implementation adds signature-related packet fields and extends INET's AODV packet serialization. RREQ, RREP and RERR messages are signed on transmission. The documented receiver-side verification covers RREQ and RREP; incoming RERR verification is not implemented in this research scope.

The evaluation code is organised around packet-delivery ratio, end-to-end delay, throughput, routing overhead and cryptographic energy cost. The supplementary 50 Mbps experiment is kept separate from the main 2 Mbps analysis.

## Implementation architecture

```text
OMNeT++ 6.3.0 + INET 4.6.0
             |
       AODV routing
             |
  AODV packet serializer
             |
   Signature-scheme API
       /          \
   OpenSSL       liboqs
   ECDSA       ML-DSA-44/65
             |
     Scalar/log outputs
             |
   Python extraction and
   statistical/figure tools
```

The INET integration is delivered as a version-specific source overlay under `patches/inet_overlay/`. The overlay is applied to a clean INET 4.6.0 source tree by the provisioning scripts. It is a reconstruction against the official INET release, not a claim to have recovered the exact byte-for-byte contents of the lost local WSL working tree.

## Verified build, smoke tests and full campaign

The pinned CI build and representative smoke-test workflow completed successfully on 20 December 2026. It provisioned and compiled the OMNeT++/INET environment, checked the cryptographic wrappers, ran the Appendix E verifier tests and completed representative signed, unsigned and high-bandwidth AODV simulations.

[View successful GitHub Actions build and smoke-test run](https://github.com/idrismakr-png/pqc-manet/actions/runs/50656557719)

The subsequent full-campaign workflow also completed successfully on 20 December 2026:

[View successful full 512-run campaign and result artifact](https://github.com/idrismakr-png/pqc-manet/actions/runs/50665349453)

The campaign's output-audit script checked the expected scalar and log files for 390 authenticated, 110 unsigned and 12 supplementary high-bandwidth simulations. It also checked for empty outputs, abnormal log endings and simulation errors. The workflow then regenerated the analysis outputs and figures and uploaded the results archive.

The uploaded artifact, `pqc-manet-full-thesis-reproduction`, is approximately 205 MB and is scheduled to expire on 20 March 2027. Open the Actions run above and use its **Artifacts** section to download it. The campaign ran against source revision `72844b0a737364ecff7fb04e0db66cfb4c12b011`; subsequent changes to this branch are documentation and workflow housekeeping.

**Academic boundary:** this repository run is a separate reconstruction and validation record. It does not amend the MPhil manuscript already submitted for external examination, and its outputs must not be silently substituted for the results reported in that manuscript. The RREQ forwarding re-authentication behaviour and its security-model implications are documented in the integration guide and reconstruction notes.

See [Validation status](docs/VALIDATION_STATUS.md) for the evidence, exact source revision and limitations.

## Build the research environment

Pinned environment:

- Ubuntu 24.04 LTS
- OMNeT++ 6.3.0
- INET Framework 4.6.0
- liboqs 0.11.0
- OpenSSL 3.0.13
- Python 3.12 for analysis utilities

On a clean Ubuntu 24.04 WSL2 environment or a GitHub Codespace using the supplied devcontainer:

```bash
bash scripts/provision_ubuntu_24_04.sh
source scripts/activate_lab.sh
bash scripts/check_environment.sh
python3 scripts/validate_project.py
```

Run the representative smoke suite:

```bash
bash scripts/run_aodv_smoke.sh
```

The smoke suite is the appropriate first check when setting up or reviewing the laboratory. It is separate from the longer full-campaign runner.

## Repository guide

| Path | Purpose |
|---|---|
| `src/` | Cryptographic scheme interfaces and supporting source components |
| `patches/inet_overlay/` | INET 4.6.0 AODV and packet-serialization overlay |
| `simulations/` | Network definitions and experiment configurations |
| `environment/` and `.devcontainer/` | Pinned toolchain and development-environment definitions |
| `scripts/` | Provisioning, smoke runs, optional campaign execution, extraction and analysis |
| `tests/` | Parser and analysis regression tests |
| `reference_results/` | Dissertation-reported reference summaries, retained for comparison—not raw new simulation output |
| `docs/` | Setup, reconstruction assumptions, validation status and research notes |

Technical documents:

- [Reconstruction notes and documented assumptions](docs/RECONSTRUCTION_NOTES.md)
- [INET AODV integration guide](patches/INET_AODV_INTEGRATION_GUIDE.md)
- [Environment setup](docs/ENVIRONMENT_SETUP.md)
- [Validation status and CI evidence](docs/VALIDATION_STATUS.md)

## Research and implementation boundaries

- The public key is carried with a signed packet, but this project does not implement a certificate authority or a PKI trust-binding mechanism. Verification against the supplied key is not proof of a certified sender identity.
- Incoming RREQ and RREP verification is implemented; incoming RERR verification remains outside the documented scope.
- The cryptographic-energy estimate uses the stated 100 mW CPU-power assumption.
- The RREQ forwarding path handles a change to the authenticated destination-sequence field by re-authenticating the modified forwarding copy. This reconstruction-specific behaviour and its difference from the submitted manuscript's described security model are documented in the integration guide and reconstruction notes.
- The INET overlay is reconstructed from the available research specification and official INET source; it is not represented as a recovered original local patch.

These boundaries matter when interpreting the code and relating this reconstructed lab to the already-submitted manuscript.

## Optional full experiment pipeline

The repository retains the configuration matrix and scripts for the 390 authenticated, 110 unsigned and 12 supplementary high-bandwidth runs (512 network simulations in total). The full runner is:

```bash
bash scripts/run_full_thesis_experiment.sh
```

This is a separate, long-running research workflow—not a requirement for inspecting the source tree or reviewing the completed build/smoke evidence. Its outputs must be treated as a separate execution record and not as a change to the submitted manuscript.

## Academic use

This repository is provided as a technical research-lab reference showing the implementation structure, pinned environment, validation approach and documented limitations associated with the MPhil work. For questions about the manuscript's reported results, use the submitted dissertation as the authoritative examination document and distinguish its reported results from any independently generated repository outputs.
