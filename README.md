# From Civil Aircraft System Architectures to Failure Logic Models

**Knowledge-Driven Reasoning Across Architectural Levels** · Supplementary replication files

Can a change to one connection alter a propagation process even when the same faults still cause loss of output? Run this example from the repository root with a fresh output folder. The original study used Python 3.12.4 and its standard library only. See [execution notes](environment/README.md) for the portable replay.

~~~text
python -X utf8 -B run.py example --case control --out output_control
~~~

The command compiles six local models. It evaluates two failure conditions on the original wiring and the one-wire edit, then checks the restored wiring. All six use the declared backup receiver interpretation. The switch loses its output under failure condition 2 (FC2). For each design, the program checks 10,368 mutually compatible equipment states against the generated branches.

Open `output_control/port_examples.csv`. Compare the rows for `C3.Out`. With `E2 P4` the edit prevents loss of output. With `E2 F1 P4` the output is still lost even though a healthy computer 3 now supplies data. Here F1 denotes an internal failure of computer 1. The [control-system notes](docs/control.md) trace both states.

| Output under `output_control/` | Expected result |
|---|---|
| [`figure15.csv`](figures/control/figure15.csv) | FC2 changes in 120 states. In another 600 states only the specified process changes while FC2 remains true. |
| `state_differences.csv.gz` | Paired state keys and port values for both targets |
| `cutsets_common.csv` | 81 minimal cut sets present in each design |
| `cutsets_removed.csv` | 21 members of the original set only |
| `cutsets_added.csv` | 21 members of the edited set only |
| `G/` | Locally generated logic and evaluated records by model |

## What other readers can check

Engineers specify the connections and local responses. The program derives sufficient conditions for the selected observation. A branch can require a healthy device or a particular input. A projection onto positive fault events can therefore lose information.

**Audit supplied records.** Check the release hashes and reconstruct the reported statistics. This mode reads the stored G records. It also repeats some independent checks, including symbolic projection for five models. It does not regenerate the G branches.

~~~text
python -X utf8 -B run.py verify --out output_verify
~~~

**Repeat the computations.** Start the common generator with each of the 32 local inputs. The full command also replays the selected knowledge trials and the joint observation study. Historical comparators remain separate from the inputs to the generator.

~~~text
python -X utf8 -B run.py reproduce --out output_full
~~~

Read `run.json` for command status. A successful run returns zero and leaves only the header in `differences.csv`. The full commands write `models.csv` and `claims.csv` under their respective output folders. The latter distinguishes measured results from source checks. Missing evidence remains marked even on a successful run. For Table 13 open `records/table13.csv` under the same output folder. Expect 128,233 model records and 328 branches. Of the 77,307 determinate records, 31,511 meet the model-specific target. Keep 50,926 unresolved records separate.

## Figures 13–16

| Figure | Manuscript content | Replication files |
|---|---|---|
| 13 | Control system power and data connections | [Components](figures/control/figure13_nodes.csv) and [connections](figures/control/figure13_edges.csv) |
| 14 | Partial fault tree for loss of system output (FC2) | [Gate relations](figures/control/figure14_relations.csv) and [state-by-state checks](data/control/reference_gates.csv.gz) |
| 15 | Effects of rewiring power supply 3 | [Counts by target](figures/control/figure15.csv) and [state differences](figures/control/state_differences.csv.gz) |
| 16 | Effect of display failure order on the engine and warning display | [All 20 sequences](figures/figure16.csv), including the two shown in the figure |

## Evidence and reuse

- [Supplementary methods](Supplementary_Methods.md) defines the claim boundaries and the observation predicates.
- [Evidence index](coverage.csv) maps the manuscript to the computation. Use `submission_label` for the current manuscript. `draft_label` and the page numbers in `manuscript_location` refer to the earlier Chinese draft.
- [Model index](models/index.csv) identifies every Table 13 input. [Data dictionary](docs/dictionary.md) includes a worked brake branch and a program map.
- [Supply study](docs/hydro.md) explains coverage checks. [Knowledge study](docs/knowledge.md) documents applicability and the shared design parameters.
- [Source notes](docs/sources.md) identify the external material needed to audit the transcriptions. Publications and scanned figures are excluded.
- [Verification notes](checks/README.md) explain what a match means. [Environment](environment/README.md) records the tested setup.

Use a short local path. Each run requires a new destination. If a check stops, keep the directory and inspect the first discrepancy in `run.json`. For a missing input or a hash failure, compare the checkout against `SHA256SUMS`. Preserve exact line endings and include dotfiles when copying the tree. Legacy input annotations are retained for reproducibility. See the [G and J glossary](models/glossary.csv) or the [K glossary](data/K/glossary.csv) for English readings. The package makes no network requests. No access to an earlier project directory is required.
