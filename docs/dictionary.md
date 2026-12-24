# Data dictionary and executable lineage

Paths in code spans start at the package root. All tables use UTF-8. Read comma-separated values with quoting enabled. Parse embedded objects as JavaScript Object Notation (JSON). Files ending in `.jsonl.gz` contain one JSON object per line after gzip decompression. A compressed comma-separated table has the suffix `.csv.gz`. Keep bit strings such as `01` as text. A blank witness field means no such row was selected. Row zero is a valid witness.

## System logic (G)

[Model index](../models/index.csv) uses a distinct key for each scenario, including reruns that restore the original design. Each `input_file` names a human-specified model. Each `model_file` contains the generated relation. Use `model_id` and the complete assignment `x` for joins. Within a model each axis takes exactly one of its declared values. Reuse of an axis preserves common identity. Restoration contributes records to Table 13 but supplies no new design evidence.

| Data | Meaning |
|---|---|
| `target` | Output port and required literal value. Read the actual encoding before counting failures. |
| `nodes[port].in[role]` | Link identifier followed by the producing port. The order in `types[type].inputs` fixes the argument positions. |
| `types[type].rows` | The first entry selects a local state. The input pattern selects a response in the last entry. An asterisk accepts any value in that position. |
| `ports[port].rows` | Compiled rows with zero-based local identifiers. `active` counts assignments satisfying the row guard in the compilation. |
| `model.json` field `Q` | Array of sufficient branches. A branch accepts the listed values of each axis in `when` and conjoins restrictions across axes. Omitted axes retain their full domains. Its proof describes one witness. |
| `states.jsonl.gz` | `Y` flags a possible target response and `N` a possible contrary response. A target is established at (1,0). The opposite is established at (0,1). At (1,1) the verdict remains unresolved. The row bit `Q` records membership in the branch union. |
| `gap` and `alternatives` | Missing local rows leave the declared output domain open. The first field lists affected ports. The second counts evaluated response paths. Distinct paths can agree at the target. |
| `ports` and `ref` in a state | Computed signal values and the computed target readout. A question mark marks a nonunique value. The separate comparison records live under `expected/ports`. |
| `candidates.csv.gz` where enabled | At the settings in `fixed`, require the event set in `events` and allow all compatible additional faults. The first value of a fault axis is nominal. Empty event sets are retained. `count` measures compatible assignments. |
| Candidate witnesses | `witness` points to the first compatible assignment. `negative` selects a contrary result and `missing` selects an ambiguity involving gaps. These indices count state lines from zero in that model. |
| Candidate status | No compatible state gives INFEASIBLE. A known counterexample gives INSUFFICIENT. Remaining ambiguity due to missing rows gives UNRESOLVED. Otherwise all compatible assignments support the target and give SUFFICIENT. A minimal sufficient set loses sufficiency upon every single event deletion, recorded in `drops`. |

[Branch deletion](../data/branches.csv) counts states lost from the union. [Guard relaxation](../data/relax.csv) instead drops an axis restriction from one branch. A newly admitted unresolved state cannot establish a counterexample. A restriction such as availability may be essential even when it does not name a fault.

## Worked branch for the wheel response

The [analyst input](../models/G/q9_full_MF1.json) fixes takeoff roll with no pilot command. Filter the [wiring](../figures/directed_links.csv) and [local rules](../models/local_rows.csv) by `q9_full_MF1`. Link labels and generated branch identifiers use separate namespaces. In particular, wire `q2` carries the pilot reference. Branch `q2` belongs to the [compiled model](../data/G/q9_full_MF1/model.json) under `Q`.

1. `Pilot#0` fixes zero on `Pilot.CMD_Output`. Link `q1` feeds the pedals. The observer receives the unmodified reference on `q2`.
2. Let $e$ mean electrical power available from `EPWR#0` on `q4`. With controller state $C_U$ (`Untimely_Braking`), `CTRL#4` produces one at `CTRL.CMD_Output`. Its wildcard accepts either pedal input on `q3`. Loss of power instead activates `CTRL#5` for this state.
3. Let $\ell$ mean hydraulic supply available from `HPS#0` on `q6`. Under that condition the controller command on `q5` produces one at `Actuation.CMD_Output` via `Actuation#1` in normal state $A_N$. State $A_U$ (`Untimely_Braking`) also gives one through `Actuation#4`, regardless of the command.
4. Link `q7` feeds `Wheels#1`. On `q8` the resulting wheel status of one combines with the pilot reference of zero in `Observe#1` to yield `Observer.hit=1`.

The resulting branch is $q_2=e\land\ell\land C_U\land(A_N\lor A_U)$. All three pedal states are free. The [overlap data](../figures/figure10.csv) therefore contain six matches. The operator-defined process `C` in [the observation request](../models/J/requests/u.json) requires $A_N$, leaving three matches. The remaining three meet the self-actuation condition `A` and overlap branch `q1`. For example, set both the controller and actuator to untimely braking with every other axis nominal. The command and wheel status are one. Process `C` is false, yet the system consequence holds. Merely requiring controller failure would also allow loss of hydraulic supply and cannot guarantee this system consequence.

## Joint observations (J)

A public model fixes its services and local tables. An analyst request supplies the process predicate. In the brake views `phi` is the assigned target bit and `p` tests receipt of a command at the actuation input. For unintended braking, `chi` requires an untimely actuator response without that command. For loss of braking, `chi` requires a failed actuator despite a command. Both require hydraulic availability. The pedal process `T` in the unintended-braking partition requires a powered healthy controller. A normal local state alone leaves the power input unspecified.

`models/J/answer_plans` contains the scripted evidence sources used by the broker. The worker starts with the public model and request. The original `basis` labels in requests identify analysis instructions. They provide no observations. In `data/J/traces`, each `.events` file records transactions. Each `.answers` file records the session and its steps. Join on the model and session identifier, retaining the step order within a chain. Read `pre` and `post` against the snapshots in `data/J/models`. A null answer leaves the field open. A joint bit string follows the view order and uses one common design assignment across components.

In [the X20 sessions](../tables/x20.csv), `bb2896e1b9d2` gets zero for the healthy unpowered controller. Its second view returns `11` and its last view returns `10`. Chain `35d478f284ba` receives one and reverses these results. In `12045d1ccfb9` the source declines. Both joint views still fix the first bit to one. Each chain asks once at its second view. The initial system-only question requires no reply.

## Program correspondence

| Entry | Scope |
|---|---|
| `src/common/build.py` | G compiles local relations over the finite product of axes. |
| `src/common/eval.py` | Evaluates the sealed port model by forward traversal and checks sufficient branches. |
| `src/common/compare.py` | Joins separate port references by assignment after evaluation. |
| `src/records.py` | Recounts the archived or regenerated G tables. For two display models, [the supplement](../data/stage_supplement.csv) identifies the intermediate fields joined from `x_first` or `x_auto` at the same assignment. |
| `src/control.py` | Reconstructs control wiring comparisons. [Control notes](control.md) explain cut-set identities. |
| `src/hydro/run.py` | Replays the scope checks and supply comparisons described in [the supply notes](hydro.md). |
| `src/knowledge/run.py` | Runs the [knowledge subset](knowledge.md) with explicit trial keys. |
| `src/five.py` | Reconstructs the five-model observation comparison from K records. |
| `src/joint/joint.py` | Brokers J requests. The worker uses the local symbolic model in `logic.py`. |
| `src/joint/forward.py` | Calculates the separate forward reference used by `compare.py` in the same directory. |
| `src/observations.py` | Joins the observation slices. The [five-model table](../tables/five_models.csv) and [joint checks](../data/J_check/check_joint.csv) have overlapping scope. |
| `src/claims.py` | Measures indexed claims from the selected records. |

The [G and J glossary](../models/glossary.csv) preserves the original annotations alongside their English readings. [K has its own glossary](../data/K/glossary.csv). The original annotations retain working-page references and historical model labels. These columns document the input provenance and never supply expected numerical results.
