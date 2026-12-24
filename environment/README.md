# Execution environment

The author-side check used 64-bit Windows 11 (build 26200) and CPython 3.12.4 from Anaconda. The scripts import only Python standard-library modules and the local research modules. Install a matching Python interpreter and check `python --version` in a shell. No package installation or environment export is required.

Use `python -X utf8 -B` as shown in the [quick start](../README.md). The wrapper starts an isolated interpreter with `-I -B -S -X utf8`. It disables site initialization and environment-based import paths. Keep assertions enabled. Run from the repository root, with a short writable local path for new outputs. Release files use UTF-8. Legacy notes inside data fields retain their original encoding and wording for comparison.

All computations run offline. The manuscript 7 replay also targets Linux with CPython 3.12.16. The original Windows release was tested on the system described above. Two text writers preserve the original CRLF line endings across platforms. The knowledge driver writes `.requests` records in this format and the joint study writes `baseline.json` in the same format before creating the three seals. A Linux replay of the original log writer produced LF endings in 28 request logs. The joint baseline also used LF on Linux, which changes the dependent seals. The input models, inference routines, archived results and comparison criteria are unchanged.

Durations in receipts depend on the machine. They do not measure engineering effort.
