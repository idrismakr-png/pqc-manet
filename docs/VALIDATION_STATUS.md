# Validation status

**Status: successful build, smoke tests and full campaign.**

Recorded on 20 December 2026.

## 1. Pinned build and representative smoke tests

[GitHub Actions run #116 — PQC-MANET project validation](https://github.com/idrismakr-png/pqc-manet/actions/runs/50656557719)

The run completed successfully. It provisioned and compiled the pinned Ubuntu 24.04 / OMNeT++ 6.3.0 / INET 4.6.0 / liboqs 0.11.0 / OpenSSL 3.0.13 environment.

Representative checks included:

- ECDSA, ML-DSA-44 and ML-DSA-65 cryptographic wrapper checks.
- Genuine Appendix E ML-DSA-44 verifier suite: 24 of 24 cases passed.
- Representative signed and unsigned AODV network runs.
- A representative 50 Mbps AODV / UDP / PingApp run.
- Selected smoke simulations completed normally; signed smoke outputs recorded zero signature-verification failures.

## 2. Full campaign completion

[GitHub Actions run #8 — Full MPhil thesis experiment reproduction](https://github.com/idrismakr-png/pqc-manet/actions/runs/50665349453)

The workflow completed with **success**. Its full-campaign step and the subsequent upload step both completed successfully.

The campaign output-audit script checks the expected files for:

| Dataset | Required outputs |
|---|---:|
| Authenticated AODV | 390 |
| Unsigned AODV baseline | 110 |
| Supplementary 50 Mbps AODV | 12 |
| **Total** | **512** |

For each expected run, the audit checks that the scalar file and log exist and are non-empty, that the log ends normally with `End.`, and that the log does not contain an OMNeT++ `<!> Error:` marker. The runner then extracts per-repetition metrics, regenerates summary/statistical tables and figures, and reconciles crypto-energy outputs.

### Archived workflow artifact

- Name: `pqc-manet-full-thesis-reproduction`
- Size: 204,784,370 bytes (approximately 205 MB)
- Expiry: 20 March 2027
- Access: open Run #8 above and download the artifact under **Artifacts**.

The completed campaign used source revision:

```text
72844b0a737364ecff7fb04e0db66cfb4c12b011
```

The later updates to this branch changed documentation and workflow triggering only; they did not change the simulation source used by that completed run.

## 3. Interpretation and academic boundary

The completed workflow provides evidence that the reconstructed source tree builds, the selected smoke tests pass, and the configured 512-run campaign and analysis pipeline execute successfully.

It does **not** by itself establish that every newly generated numerical aggregate is identical to the values reported in the MPhil manuscript already submitted for external examination. In particular:

- The INET overlay is a reconstruction against official INET 4.6.0, not a byte-for-byte recovery of the lost WSL working tree.
- The RREQ forwarding correction re-authenticates a forwarding copy when an intermediate node changes the authenticated destination-sequence field. This affects the security model and can affect signing counts, overhead and cryptographic energy.
- The public key is transported with packets, but certificate/PKI trust binding is outside the implementation scope.
- Incoming RERR verification remains unimplemented.

The submitted manuscript remains unchanged. This repository and its independently generated workflow outputs are maintained as a technical research-lab companion, not as an amendment to the examined document.

## 4. Future execution policy

The full-campaign GitHub Actions workflow is now **manual-dispatch only**. Normal code/documentation updates and pull-request validation do not automatically launch another 512-run campaign.
