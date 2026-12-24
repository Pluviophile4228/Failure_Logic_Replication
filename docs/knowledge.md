# Knowledge applicability and alternative designs

## Scope and input contract

The K subset uses the same port compiler as the system runs. Its 32 trial identifiers denote question sessions on ten public inputs. They do not add 32 models to the population in Table 13. In particular, a trial can process all possible interpretations while changing only the answers served to its questions. [Trial index](../data/K/trials.csv).

A local model such as [the dual-channel input](../models/K/public/49c95561deb4.json) records a failure observation and its receiver. Local input roles are linked to a producing node. Rules declare compatible component types and the roles they need. The field "when" limits the context. An empty rejection list means all tests for that rule matched. A question mark in the engineering evidence never supplies a nominal value. The table below defines the principal row types.

| Field | Reading |
|---|---|
| catalog | Potentially unresolved design facts and their allowed values |
| designs | Complete assignments to those facts. Numbering is local to a trial |
| kind = X | One complete equipment state at fixed external settings |
| kind = J | Positive event requirements at fixed external settings. Check every feasible extension |
| YES on J | At least one extension exists and all guarantee the target |
| NO on J | A counterexample exists. The counter index addresses an X row |
| IMPOSSIBLE | No feasible extension. Excluded from sufficiency counts |
| GAP | Missing information still affects the answer |
| OPEN | Surviving design interpretations disagree |
| REFUSE | The reduced matching method cannot select a unique rule |
| 01 | A local joint input follows the recorded pin order. A port output written as 01 is a set of possible bits |
| reset | Start with the original available evidence for each question |
| batch | Carry replies forward in the same trial |
| all | Ask for every initially unresolved design field before evaluation |

The [annotation glossary](../data/K/glossary.csv) translates the original text used in model annotations and query prompts. The shared machine-readable tokens and local row identifiers are kept unchanged. In a query about a missing rule cell, the prompt may name an entire device type. The rule ID and applicable rows identify the devices actually using the cell.

## Feedback use can remove one minimal cut set

Figure 4 in *Exploring Typical Issues in Application of Fault Tree Analysis to Airborne Systems Safety Assessment* motivates the allocation of the command function. Physical cross-connections and their uses are explicit study assumptions. A functioning sensor supplies usable feedback. A functioning computer needs a permitted input with usable feedback. A lost computer cannot issue the command. A single valid channel suffices at the stable demand instant. Equipment losses persist until then. No independent switching delay is inferred.

Input 49c95561deb4 supplies both cross-connections. For each side i, permission Ui is 0 for monitoring and 1 when the other sensor may supply the computation. Both eligible rules require the one-valid policy with local and cross pins. The other rule fails its permission test. The output criterion OUT is 1 for loss of command.

In [X10](../tables/dual_X10.csv), S1 and C2 have failed. The second side only monitors. The first computer sees 01 in both trials, with the local bit first.

| Trial and retained interpretation | C1 rule | C1 output | C2 output | OUT | Term |
|---|---|---:|---:|---:|---|
| bcdfc79e05 / 0 | monitor | 0 | 0 | 1 | q4 |
| 21fa719d97 / 2 | alternate | 1 | 0 | 0 | none |

This change removes the S1.loss + C2.loss minimal cut set. Granting permission only on the second side instead removes C1.loss + S2.loss. [Exact member lists](../tables/dual_A2.csv) report four sets with neither permission and two with both. The executable check joins all 64 selected X rows to [archived local matches](../data/K/a2_reference.csv) and [historical branch guards](../data/K/a2_references_terms.csv). A local identifier such as C1#1 must be interpreted with its selected rule and design. A control using only type and wiring also omits several applicability attributes. It abstains when selection is ambiguous. An abstention is not an incorrect classification.

Input 727f06719540 also varies connection presence Li. With feedback absent on a side, permission on that side need not be resolved for the question. Among [256 X questions](../tables/dual_A3.csv) across 16 supplied designs, 224 have immediate answers and 32 require evidence. J gives the same split, so the combined counts are 448 and 64. [Batch reading](../tables/dual_queries.csv) consumed 48 replies compared with 64 for full reading. These are query counts under a fixed order. They do not measure effort or establish optimality.

## Brake response under four fixed completions

The observations use the local wheel model derived from Figures Q.9-2 and Q.9-3. The unpowered controller outputs for an otherwise nominal controller and for untimely braking are distinct design fields. The nominal bit comes first in the four judgement columns of [the combination table](../data/K/brake_combinations.csv). Trial 2e90a6ef7a evaluates the commanded landing condition. Trial 167596f063 evaluates braking without a command during the takeoff roll. The wheel observation does not measure a percentage of lost braking capacity.

For each goal, 148 of the 256 candidate subsets are infeasible because of mutually exclusive states of the same device. Across all four completions, 72 of the 108 feasible subsets suffice for the landing observation. None suffices for the takeoff observation. Every feasible non-sufficient subset has an exact non-target extension shared by all four designs. The [144 shared examples](../data/K/brake_counterexamples.csv) use the original X indices. The four designs can still give different answers at an exact state.

## Valve applicability and the pressure boundary

The landing-gear example uses the hydraulic arrangement in Figure 4 of the landing system case study. The analyst supplies a steady response for the electrovalve using section 3.2 and Figure 9. The extension doors are open. Demand and electrical signals are stable. The pressure analysis excludes bypass supply and residual pressure. It concerns available pressure at the extension inlets. A downlock conclusion would require further evidence.

[Applicability records](../tables/table11_applicability.csv) compare both physical valve instances. In stage C1, the metering and shutoff rule K2.K3.1 has a compatible pressure pin but fails the type test. In C2 an electrical input is also present and that rule fails the interface test as well. C3 introduces EV. A healthy valve passes pressure when energized. The zero state suppresses output. The larger catalogue also includes a persistent through state. Under the fixed external settings of supply present and both valves energized, [the single-event cut sets](../tables/table11_cuts.csv) are general.zero and extend.zero. Other external settings do not enter this count.

C4 leaves one EV cell open at inlet pressure 1 and drive 0. A single design bit serves both valves. [The per-state table](../tables/table11_gear.csv) records each pair of complete port vectors. Its first observation is loss of pressure at all three inlets. Its second adds the process in which the general valve delivers pressure and the extension valve has persistent zero output. Its third pairs the original loss criterion with the general outlet. The affected state counts are 3 / 5 / 5 for the smaller catalogue and 7 / 9 / 9 for the larger one. C4alt changes the supplied answer. C4ref withholds it.

To reconstruct Figure 12, use [the outlet witnesses](../figures/gear/paths.csv), trial 31257e5f22, X18 or X22. Both have source pressure with a nominal general valve on low drive. The two states differ only in the extension drive. At either state, changing the shared response bit from 0 to 1 changes the general outlet in the same direction. The failed extension valve keeps all three inlets at 0. The process bit changes even though the loss criterion remains 1.

## Replay boundary

The wrapper stages selected local models with an answer service. It runs the original driver and restricts the solver to its public model and compiler after Python imports. Its local-model generation enumerates finite states and design assignments. The separate five-model symbolic exercise uses selected trials from this archive as comparison data. Stage K does not perform the symbolic calculation.

After generation the wrapper checks the archived files by relative identity, then checks the trial outputs against the archived forward decisions. It reconstructs the published tables from local-model results. Object key order is immaterial. For model digests affected by object key order, seals are checked against their respective model bytes and design assignments. Array positions and port values are preserved. The archived forward reference is not regenerated by this entry. A prior comparison that cached by wiring alone mixed response tables across designs. The retained version incorporates the completed cells into the cache identity.

Run the following from the package root with a fresh output directory for each command.

~~~text
python -X utf8 -I -B -S src/knowledge/run.py verify k_verify
python -X utf8 -I -B -S src/knowledge/run.py reproduce k_replay
~~~

The first command recounts archived evidence. The second derives the local trial results anew. Both produce run.json and a discrepancy list. Inputs for each trial are indexed by models/K/series.json. Answer files are visible to the driver only during inference. Recalculated tables are written directly under the requested directory. Archived model traces are under data/K/runs. Historical intermediate Markdown renderings and their old directory digests are omitted from that archive. The model JSON files retain the complete logic.
