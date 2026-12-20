# Validation status

Last recorded successful build/smoke validation: **20 December 2026**.

## Successful CI evidence

[GitHub Actions run #116 — PQC-MANET project validation](https://github.com/idrismakr-png/pqc-manet/actions/runs/50656557719)

The run completed successfully and reported passing project-validation and build/smoke jobs. The build job provisioned the pinned software stack and compiled the actual OMNeT++ 6.3.0 / INET 4.6.0 environment used by the AODV integration.

Representative smoke checks included:

- ECDSA, ML-DSA-44 and ML-DSA-65 cryptographic wrapper checks.
- The genuine Appendix E ML-DSA-44 verifier suite: 24 of 24 cases passed.
- Representative signed and unsigned AODV network runs.
- A representative 50 Mbps AODV / UDP / PingApp run.
- All selected smoke simulations completed normally at the configured simulation end time; the signed smoke outputs recorded zero signature-verification failures.

The workflow uploaded a smoke-evidence artifact named `pqc-manet-build-smoke-evidence`. GitHub Actions artifacts are retained for a limited period; use the run page to check current artifact availability.

## What this evidence does—and does not—establish

This evidence establishes that the pinned toolchain can be built and that the selected cryptographic, verifier and representative AODV smoke checks passed in CI.

It does **not** establish that:

- all 512 planned network-simulation repetitions have been executed;
- the complete statistical analysis and all figures have been regenerated from a new full campaign;
- the newly reconstructed implementation reproduces every numerical result reported in the submitted manuscript; or
- the reconstruction-specific RREQ forwarding correction has been incorporated into the manuscript submitted for external examination.

The repository retains the complete experiment configuration and optional runner scripts as research infrastructure. The full-campaign workflow is manual-dispatch only, so normal documentation updates and repository review do not launch a large experiment.

## Reproducibility rule

A full-campaign claim must be supported by a completed workflow run, archived raw `.sca` and `.log` outputs, a successful campaign-output audit, and analysis regenerated from those outputs. A build or smoke-test pass must never be described as a completed 512-run reproduction.
