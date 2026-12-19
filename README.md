# PQC-MANET experimental project — reconstructed from latest dissertation

This package rebuilds the research experiment files around the latest uploaded MPhil dissertation. It is a reconstructed source overlay and run/analysis toolkit; it is **not** a recovered copy of the old WSL filesystem or a complete INET source checkout.

## Experiments included

| Dataset | Configurations | Repetitions | Runs | Output area |
|---|---:|---:|---:|---|
| Main authenticated AODV (2 Mbps) | 39 | 10 | 390 | `results/main_authenticated/raw/` |
| Unsigned AODV baseline | 11 | 10 | 110 | `results/unsigned_aodv/raw/` |
| Supplementary high-bandwidth (50 Mbps) | 4 | 3 | 12 | `results/high_bandwidth_50mbps/raw/` |
| ML-DSA-44 integrity suite | 24 cases | standalone | — | `docs/appendix_E1_test_experiment_a.cpp` |
| Synthetic negative control | 24 cases | standalone | — | `docs/appendix_E2_test_synthetic_control.cpp` |

The high-bandwidth experiment stays separate from the main 390-run analysis.

## Target software

- OMNeT++ 6.3.0
- INET Framework 4.6.0
- liboqs (documented environment: 0.11.0)
- OpenSSL (documented environment: 3.0.13)
- C++ compiler compatible with the selected OMNeT++ toolchain

This archive does not bundle OMNeT++ or INET. Place an INET 4.6.0 checkout in `./inet` or set `INET_ROOT`, and make sure the AODV network example is built with the additional wrapper and packet modifications described in `patches/INET_AODV_INTEGRATION_GUIDE.md`.

## Quick validation

```bash
python3 scripts/validate_project.py
python3 -m pip install -r requirements-analysis.txt
python3 -m py_compile scripts/*.py
```

## Run experiments

Set `OMNETPP_ROOT` to the OMNeT++ 6.3.0 installation (default `$HOME/omnetpp-6.3.0`) and `INET_ROOT` to the INET 4.6.0 project directory (default `./inet`). The INET AODV executable must already be built.

```bash
# Run all 390 authenticated repetitions
bash scripts/run_main_authenticated.sh

# Run one configuration / repetition for a quick smoke test
bash scripts/run_main_authenticated.sh ScenarioA_50_ECDSA 1

# Run the 110-run unsigned baseline (check the provisional traffic levels first)
bash scripts/run_unsigned_aodv.sh

# Run the separate 12-run 50 Mbps experiment
bash scripts/run_high_bandwidth_50mbps.sh
```

Each repetition is written to a separate `.sca` file. Existing non-empty `.sca` outputs are skipped so interrupted batches can be resumed. Simulation logs are saved beside the scalar file.

## Analyse

```bash
python3 scripts/extract_simulation_metrics.py \
  --input results/main_authenticated/raw \
  --output results/analysis/main_per_repetition.csv

python3 scripts/aggregate_main.py \
  --input results/analysis/main_per_repetition.csv \
  --output-dir results/analysis

python3 scripts/analyze_high_bandwidth.py
```

The parser reports missing metrics as NaN/blank instead of assuming zero. Throughput uses the dissertation's PingApp 56-byte payload and 300-second simulation duration. It is therefore the PingApp-derived throughput measure, not the combined Ping+UDP throughput reported for the supplementary multi-traffic experiment. The published high-bandwidth aggregate results are kept separately under `reference_results/`.

## C++ wrapper files

`src/` contains the common interface, liboqs ML-DSA wrapper (44 and 65), and OpenSSL ECDSA-secp256k1 wrapper. These files are a source reconstruction from Appendix A declarations and the archived WSL terminal output. They need to be integrated into the INET AODV build target as described in `patches/INET_AODV_INTEGRATION_GUIDE.md`.

## Reconstruction limitations

Read `docs/RECONSTRUCTION_NOTES.md` before running the unsigned baseline or claiming an exact reproduction. The final dissertation does not contain a full copy of the modified INET source tree. In particular, the exact two traffic conditions for the unsigned 11-condition design are not unambiguously stated; the two traffic entries in `unsigned_aodv.ini` are explicitly provisional. No result data have been invented or included.


## Laboratory environment

The exact-version Ubuntu 24.04 provisioning workflow is documented in [`docs/ENVIRONMENT_SETUP.md`](docs/ENVIRONMENT_SETUP.md). Run `bash scripts/provision_ubuntu_24_04.sh` inside a clean Ubuntu 24.04 WSL2 distribution, or create a GitHub Codespace using `.devcontainer/devcontainer.json`. The installer pins OMNeT++ 6.3.0, INET 4.6.0, liboqs 0.11.0 and OpenSSL 3.0.13 to match the latest dissertation.

The GitHub Actions workflow validates the reconstructed files; it does not run the full simulation campaign. The upstream INET tree still needs the research-specific AODV and energy-storage modifications integrated from the supplied excerpts before the simulation runners can be used.
