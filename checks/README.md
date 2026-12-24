# Interpretation of checks

The manifest [SHA256SUMS](../SHA256SUMS) is the expected file list for this release. It excludes itself and new execution directories. Its entries contain a SHA-256 digest followed by two spaces and a relative path. Preserve the top-level dotfiles. The audit command in the [quick start](../README.md) checks each listed file and the inventory under the packaged subdirectories. Keep personal material outside this tree.

The generator consumes one local input per model. Its seal binds that input to the output model before forward comparison. The harness checks the model digest against its own bytes, then compares its full parsed content with the stored model. The order of keys in `gap_reach` can depend on set iteration. This affects a dependent digest. Both digests must still verify against their own files. Array order and every model value are retained. For compressed tables comparison may disregard the gzip header. Object keys in machine records may be serialized in a different order. Timestamps and working paths belong to run receipts.

The new `checked.csv` records artifact comparisons. Nested audits report detailed key counts. The G comparison uses the exact state assignment, with additional stage fields joined only at matching display keys. Control candidates use the set of event identities. For the knowledge trials, design numbers are local to a trial. Joint comparisons retain the session prefix and the current evidence snapshot.

| Status | Interpretation |
|---|---|
| REPRODUCED | The full command computed the indicated measure and compared it with the declared check. |
| ARCHIVE_ONLY | The corresponding source run is represented by saved records. The verify command conservatively uses this status for all numerical recounts. |
| SOURCE_CHECKED | A definition or manually transcribed relation can be inspected at its source. |
| BLOCKED | The indicated comparison lacks necessary information. |
| MISMATCH | A comparison failed. Preserve the new directory before investigating. |

A process exit code of zero establishes agreement within the declared checks. For example, the historical intermediate discrepancies in the control samples remain in the data. Matching the study record preserves those discrepancies. Provenance and permission for redistribution remain separate questions.

The full run checks G against archived port references. Its K subset retains independent archived trial references. The J comparison regenerates a separate forward interpretation. A second program can share the first program's engineering assumptions. These checks cannot establish correctness of the underlying engineering declarations.
