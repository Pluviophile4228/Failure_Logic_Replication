# Control system | Evidence for the wiring comparison

## What a changed wire can change

The control system has three primary channels and one backup. Each primary computer feeds a voter. A switch receives the vote and the backup computer output. The study evaluates misleading output (FC1) and loss of output (FC2) after the model settles. The voter and switch have no failure events of their own in this example.

The [node list](../figures/control/figure13_nodes.csv) and [directed links](../figures/control/figure13_edges.csv) describe Fig. 13. The original wiring has 13 components and 13 intercomponent links. Engine 2 drives supplies 2 and 3. Engine 3 drives supply 4. The controlled edit changes only the source at P3.In from E2.Out to E1.Out. A separate run restores the original connection.

Each engine or supply is either healthy or failed. A computer can be healthy. An internal failure and an erroneous computation are mutually exclusive alternatives to that state. The archive uses E2 for an engine 2 failure and P4 for a supply 4 failure. F1 means an internal failure of computer 1. W1 denotes an erroneous computation by that computer. Full G specifications use C1.Failure and C1.Erroneous respectively. A healthy computer can lose power.

The following observations use the same supplemental interface rule throughout. In the alias version, the switch interprets no_data as data_ko only on its backup input. C4.Out retains the value no_data. This is a declared interpretation for the study. In the open version the missing mapping remains unresolved when the backup is needed.

| Exact faults with all other devices healthy | Original | Edited | Restored |
|---|---|---|---|
| E2 P4 | FC2, branch q38 | No FC2 | FC2, branch q38 |
| E2 F1 P4 | FC2, branch q38 | FC2, branch q40 | FC2, branch q38 |

For E2 P4, engine 2 stops powering two primary computers. With supply 4 failed, the backup also produces no data. After the edit, the healthy third computer obtains power from the engine 1 path. Two primary computers now return valid data and the switch no longer reports loss. The [port records](../figures/control/port_examples.csv) include both sides of the receiver conversion.

For E2 F1 P4 the first computer also fails internally. The edited connection still restores C3.Out to data_ok, but one valid primary output cannot restore the vote. FC2 therefore persists. In the original case q38 requires just E2 and P4. In the edited case q40 also requires that computer 1 has failed internally or computes an erroneous result. The edited minimal cut sets include E2 F1 P4. The original set E2 P4 is no longer sufficient. These branch identifiers refer to the G models n_original_alias_FC2 and n_rewired_alias_FC2. They are local to each model.

For Fig. 15, the analyst requests a specific process. It requires a healthy computer 3 with supply 3 off, a no_data response at C3.Out and an invalid vote. The process flag is the conjunction of this local condition P with the target y of that run. A process-only change requires y to hold on both sides. A change in P while both targets are false contributes nothing.

| Goal | Outcome changes | Process only | Either |
|---|---:|---:|---:|
| FC1 | 12 | 60 | 72 |
| FC2 | 120 | 600 | 720 |

[Directional counts](../figures/control/figure15.csv) use 01 for false to true. For FC2 each direction contributes 60 outcome changes and 300 process-only changes. The two segments of each bar represent disjoint categories. The [changed records](../figures/control/state_differences.csv.gz) preserve the full state and the sender values with receiver fields reconstructed from the wiring and interface interpretation. Each goal uses 10,368 aligned states. The two FC2 sets of 102 minimal cut sets share [81 members](../figures/control/cutsets_common.csv). The edit [removes 21](../figures/control/cutsets_removed.csv) and [adds 21](../figures/control/cutsets_added.csv). Thus 42 is the size of the symmetric difference.

## What the two calculations compare

The G generator derives system failure logic from port relations. One exact state specifies a single value per device, giving $2^7 3^4=10{,}368$ states. A candidate combination requires every listed fault but permits further compatible faults. Of $2^{15}=32{,}768$ subsets of basic events, 22,400 contain an incompatible pair. The comparison retains them as infeasible and excludes them from sufficient combinations. For the monotone loss-of-output condition, the inclusion-minimal sufficient combinations are the minimal cut sets.

[Table 12](../tables/table12.csv) covers the original wiring. The alias FC1 model has 17 relations but no positive sufficient fault combination. Its FC2 counterpart has 51 relations and 102 minimal cut sets. The open FC1 model contains 842 exact hits. Adding P4 to each of them yields [842 unresolved states](../data/control/open_FC1_add_P4.csv). An unresolved indication admits multiple responses. Treating the stored possible-hit bit Y alone as a resolved result would corrupt this count.

A separate control implementation, N, generated the historical comparison tables. Both implementations use the same design evidence. The comparison checks implementation agreement within the declared scope. It does not supply a second engineering interpretation. The released N data comprise the response columns of the original calculation and its candidate verdicts, with the redundant positional mask removed. Files ending in _J.csv.gz contain the candidate fields. Their FC columns encode 1 for sufficient and 0 for insufficient. The question mark marks incomplete evidence, while a dash marks an infeasible subset. Min1 and Min2 flag inclusion minimality.

The postprocessor [control.py](../src/control.py) accepts results for the six alias models or all twelve control models. It checks the node-to-mode mapping and rejects duplicate identities. It requires equal key domains before comparing values, including every candidate verdict and minimality bit. G receiver values are reconstructed using the active links. The result after restoring the connection must coincide with the original value at every key. The release includes [the full comparison summary](../data/control/control_summary.json). The example command uses only the alias rows of Table 12. Reproduction of N from its original source programs belongs to the author audit. The reviewer package reads the keyed N evidence after the G calculation.

## Limits of the post hoc comparison

The page references point to the study copy of the ARP4761A workbook with the 2022-MM designation, Appendix N.7.2. Local responses come from pp. 300–302, Figs. N-15 through N-20. Consult a lawfully acquired copy. Pagination and labels in the formal edition remain unconfirmed. The package provides a study model and computed comparisons. It does not reproduce the workbook pages.

The [two reference gates](../figures/control/figure14_relations.csv) in Fig. 14 are post hoc checks based on Figs. N-21 and N-22 on p. 306. The working diagrams label both switch inputs “No Data”. Figure 14 interprets the main input as an invalid vote (`V.Out == data_ko`). The backup computer emits `no_data` on loss of power or internal failure F4. Only the backup input to the switch converts that value to `data_ko` under the supplemental mapping. W4 denotes erroneous computation. Under the original alias interpretation, both gates agree with [all 10,368 tested states](../data/control/reference_gates.csv.gz). The state count comes from the study. The printed diagrams are sources for the relationships only.

The source discusses injection order on p. 303. The present calculation compares settled states. Figures N-23 and N-24 on p. 307 give counts and display only some members. The [FC1 comparison](../data/control/FC1_exact_minima.csv) has one two-event and 33 three-event minimal exact hits with all remaining devices healthy. These counts agree by order with N-23, which shows nine selected members. Adding P4 produces a counterexample to sufficiency for every one. The [FC2 comparison](../data/control/FC2_exact_minima.csv) has three two-event and 99 three-event minimal sets. Only seven FC2 members can be matched individually to the displayed entries. A blank visible member number means no individual match was available. The other 95 lack such a check.

Tables N-2 and N-3 on pp. 304–305 give the same six concrete states. The study extracted 27 fields at each state. In the alias interpretation the terminal outcomes agree in all six, but 11 intermediate fields differ literally. Ten differences concern a no_data sender or voter input where the source table indicates data_ko. In the remaining case E2 E3 the switch input is data_ko after the declared conversion, whereas the source entry says no_data. This is insufficient evidence for a single global renaming. The [sample comparison](../data/control/sample_fields.csv) retains the terminal results and the discrepant fields. It omits intermediate agreements. With the mapping left open, two sample states have unresolved outcomes. Intermediate differences shared by both goals count once per state and field. They preclude a claim of full trace agreement.
