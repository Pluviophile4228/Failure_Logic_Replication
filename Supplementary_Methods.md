# Supplementary methods

**From Civil Aircraft System Architectures to Failure Logic Models**  
*Knowledge-Driven Reasoning Across Architectural Levels*

## S1. Scope of inference and engineering input

A system failure condition describes an outcome at a specified observation point. In this study an analyst identifies the function to be assessed and states its failure criterion in the operating context of interest. The analyst also supplies the connections between components. Each connection identifies a producer and a receiving role. A local response rule specifies what the receiver can do with the values available at those roles. A direction on a drawing is sufficient to identify a candidate producer. It supplies no pressure bound and cannot determine how an unpowered computer responds.

The reproducible calculation begins with machine-readable declarations. Engineers have already interpreted the drawings and chosen the local state vocabulary. A design fact can make a rule applicable at one port and exclude it at another. When a design decision is open, the knowledge experiments retain the admissible alternatives. A response used as an analysis assumption applies only within that trial. The executable models carry their own target encoding. For instance, a display loss can be encoded as zero, while another display observation uses the symbol `CHECK`.

A **system failure branch** specifies a condition on the modeled inputs that guarantees the selected outcome. A branch may require available hydraulic pressure. When positive fault events suffice to represent the target as in Section 5.4, a **minimal cut set** guarantees it under every compatible extension at fixed external settings. Removing any member destroys that guarantee. A **specified propagation process** adds an observation of how the outcome arose. The analyst defines that observation before the program derives its conditions. Two states with the same consequence may differ at that observation.

In the dual-channel example, the functional allocation in reference [5] identifies feedback as an input to the computation. The study separately declares whether the opposite sensor is connected and whether the local computer may use that signal. In the state labeled X10, the first sensor and the second computer have failed. Computer 1 receives `01` in both interpretations. The first bit represents local feedback. With monitor permission alone, the `alternate` rule fails its permission test. The `monitor` rule yields zero and the system loses its command. Authorizing substitution on side 1 selects the alternate rule and restores the command. The pair `C2.loss + S1.loss` disappears from the minimal cut sets. With permission on side 2 alone, the removed pair is `C1.loss + S2.loss`. The two designs have equal counts but different members.

The [trial comparison](tables/dual_X10.csv) identifies each rejected rule. The [set comparison](tables/dual_A2.csv) records the transition from four minimal sets to two as both permissions become available. The two single-permission designs each have three. These are consequences of stipulated design choices. The source figure alone cannot decide which interpretation applies.

## S2. Systems and observation boundaries

The [model index](models/index.csv) assigns a distinct identifier to each calculation in the common generator study, denoted G. A restored wiring is counted as a repeat of an input configuration. The same state can occur under different observation choices. Accordingly, a count of model records measures the size of the computational check.

| System | Models in G | Boundary of the observation |
|---|---:|---|
| Dual channel | 3 | Availability of a requested command under the declared feedback policy |
| Landing gear | 2 | Pressure at extension inlets for the declared valve and drive states |
| Wheel braking | 9 | Supply interruption or a separate wheel-response observation, as identified by the target |
| Control system | 12 | Misleading output or loss of output at the switch after settling |
| Aircraft X | 6 | Displayed format or the individual parameter and monitoring predicates in the input |

### Wheel supply and wheel response

The system functional hazard assessment (SFHA) gives a landing loss threshold of at least 80% of commanded wheel braking capability for 1.1.TL. The analyst supplies a sufficient capacity argument for a new manual demand on a wet runway. The reference capability must be positive. Supply interruption has to persist throughout the window, with no additional source or bypass. If no residual pressure or retained clamping action remains effective, loss of fresh supply at every relevant inlet prevents effective action at all wheels. The capacity contract assigns zero remaining capability to that case. A surviving path supplies no quantitative lower bound on braking capability.

Eight logical wheel positions each have a normal inlet. Each position also has a second inlet shared by alternate and emergency supply. The model distinguishes source failure from sustained obstruction of a valve. A physically shared meter retains a single fault identity on all its affected paths. The [path ledger](figures/hydro/fig07_paths.csv) connects ordered routes to these identities. The independent scope inventory checks whether every required provider has been considered. Both inventories originate in the same engineering material.

The wheel-response study uses separately declared hydraulic availability. At landing, a pilot command of one is compared with the wheel status. During takeoff roll, an action with a reference of zero constitutes uncommanded braking. These are categorical port observations. A missing commanded action in this model does not measure an 80% capacity loss. No calculation feeds this response model from the supply graph.

### Other systems

For landing gear the doors are already open. The steady-state extension comparison assumes no bypass or residual pressure. An electrohydraulic valve requires its own response rule. A rule for a hydraulic metering valve fails the type test. At a pressurized inlet and low drive, one unresolved design entry applies to both eligible valves. Changing that entry independently at the two valves would introduce combinations outside the study.

In the control system, engine 2 originally drives power supplies 2 and 3. Engine 3 drives supply 4. Three primary computers feed a voter, and the backup computer feeds the switch directly. The `open` interpretation leaves the backup receiver's handling of `no_data` unspecified. The `alias` interpretation maps that value to `data_ko` at that receiver only. The sender retains its original value. A computer can be healthy while unpowered. Each computer has a three-valued state axis because internal loss excludes erroneous computation. With seven binary axes the state count is $2^7 3^4=10{,}368$ per model.

Aircraft X uses the display configuration after the first failure as an input to the second stage. The order comparison fixes engine parameter availability and excludes manual intervention. It allows one successful automatic reconfiguration. The measured consequence concerns the engine and warning display format. An unspecified parameter mapping remains unresolved at the corresponding functional observation.

## S3. Calculation and comparison

Let $X$ be a complete assignment, including exact equipment states at the chosen external settings. At a fixed design $d$, let $F_d(X)$ contain the compatible responses. For a target predicate $\phi$, the guaranteed input set is

$$
B_d=\{X:F_d(X)\ne\varnothing\ \land\ \nexists z\in F_d(X)\text{ with }\neg\phi(z)\}.
$$

An empty response set requires a feasibility check. A determination that the target is absent requires a compatible response and exclusion of every target response. If the available evidence permits opposite outcomes, the classification remains unresolved. Changes between two completions of an unknown design entry have a different interpretation from several responses allowed under one fixed design.

The common generator compiles the directed port equations over a finite product of state axes. The same axis is reused wherever the same device occurs. It follows input roles from the selected observer to the producing ports. Local alternatives are evaluated with their shared values retained. For example, if a failure $e$ affects one of two outputs according to a common choice $w$, the deviations $e\land w$ and $e\land\neg w$ have union $e$. Independently selecting a value of $w$ for each output changes the joint relation.

The generator takes an uncovered guaranteed assignment and widens one axis at a time while excluding assignments that admit a contrary outcome. A resulting guard may overlap a guard already selected. Iteration stops when the union covers the guaranteed set. The axis order can affect the cover. The program seals the resulting equations and branches before reading archived port references. A separate interpreter enumerates responses from the sealed equations. The audit checks guard coverage against the interpreted states and compares the supplied port fields at matching state keys.

The complete-response question in manuscript Table 3 concerns pairs $(X,z)$ with $\phi(z)$ true. If a single input permits both outcomes, its target response belongs to that relation although the input lies outside $B_d$. Agreement of the branch union with $B_d$ cannot establish coverage of all target responses in that setting. The [relation tests](data/J/traces/boundaries.json) exercise such distinctions at module level. The engineering checks on design completions use deterministic response tables within each completion.

For an event set $J$, the checker restricts the exact assignments to those containing every event in $J$. An empty extension set is infeasible. A contrary response in any extension disproves sufficiency. A relevant unresolved extension without a known counterexample leaves sufficiency unresolved. Otherwise the nonempty extension set guarantees the target. This test accounts for additional faults that can prevent an unwanted action.

The knowledge trials, denoted K, compare the rule selection for each surviving design with saved forward records. The five-model symbolic check derives the observation conditions before it reads the corresponding design-specific state tables. In the joint study, denoted J in directory names, a worker keeps the replies received so far. A separate forward program computes the observation vectors. Requests and refusals are checked against the evidence available at the corresponding prefix. The directory label J is independent of the event-set variable $J$.

## S4. Reading the reported results

### Supply scope and consequence

[Table 5](tables/table05.csv) counts a total of 24 paths to 16 distinct inlets in the baseline. Removing the alternate allocation removes eight paths. Disconnecting the accumulator removes a different eight. Either change leaves 16 reachable inlets. Removing independent scope evidence preserves every path but leaves the scope unverified. In these three cases the program withholds combination generation. A blank combination list here cannot support a count of zero.

[Table 6](tables/table06.csv) identifies the six original events. In the static comparison W, a separately formulated fault tree and the generated inlet-loss condition agree on all 64 assignments. The 21 hits have four third-order minimal cut sets. In [Figure 8](figures/hydro/fig08_states.csv), branch $R$ holds in 14 states. The process $R\land\neg S$ additionally requires an unobstructed shutoff valve. In seven of the 14 states the valve itself blocks flow, leaving seven that exhibit the process.

[Table 7](tables/table07.csv) adds the hypothetical event that the selector is stuck in its normal position. Policy I allows independent emergency release. Policy D requires the relevant opening within the demand window. Of 128 feasible event sets per policy, 51 guarantee the threshold under I and 69 under D. Both have six minimal sets, with four in common. In [row 1000101](data/hydro/added_D.csv), source 1 is lost and the left alternate meter blocks flow while the selector is stuck. Policy I admits a response on route R021 with remaining capacity ratio $3/5$. Policy D precludes the necessary release permission. The ratio is a model witness. Across both policies the other 136 classifications establish no guarantee and give no count of actual aircraft outcomes.

### Commanded and uncommanded wheel action

[Table 8](tables/table08.csv) contains 108 exact states per target. The landing proxy holds in 85 states covered by five branches. The takeoff-roll consequence holds in 22 states covered by three. There are 108 feasible event sets for each. The corresponding counts of sufficient sets are 72 and zero. In particular, an extension can remove hydraulic availability and defeat unwanted braking.

The worked example in [Figure 9 wiring](figures/directed_links.csv) uses model `q9_full_MF1`. Write $e$ for electrical availability and $\ell$ for hydraulic availability. An untimely controller response $C_U$ when powered supplies a command through row `CTRL#4`. With hydraulics available, a normal actuator $A_N$ follows it through `Actuation#1`. An actuator in state $A_U$ can instead act through `Actuation#4`. The wheel observation compares the result with a zero pilot reference. The generated guard is

$$q_2=e\land\ell\land C_U\land(A_N\lor A_U).$$

The analyst's specified controller process is $\chi_C=e\land\ell\land C_U\land A_N$. Of six assignments covered by $q_2$, three satisfy this process. The other three also satisfy the actuator branch. Take normal pedals and both supplies available, with the controller and actuator in their untimely states. The command is one and the wheel acts. The process requiring a normal actuator is false. [Table 9](tables/table09.csv) reports support sizes 18, 6 and 4. The [overlap rows](figures/figure10.csv) establish a union of 22. The corresponding process counts are 18, 3 and 1. Requiring absence of a received command reduces the 18 actuator cases to 14.

In [Table 10](tables/table10.csv), varying the controller port freely can change the consequence in 18 states. Including the specified process increases the sensitive set to 36. Observing the controller output itself extends it to 108. The missing entries apply only to an unpowered controller in its normal or untimely state. Intersecting this domain with the respective sensitive sets leaves 6, 12 and 36 states per goal. The [state-level observations](figures/figure11.csv) retain this distinction.

In [session X20](tables/x20.csv), a normal controller lacks power and the actuator brakes abnormally with hydraulics available. The consequence alone requires no request. Asking whether the actuator acted without receiving a command requires the normal unpowered output. A zero answer gives joint vector `11`. A one gives `10`. A refusal leaves both possible with the consequence fixed. Observing the controller output next reuses the available answer without a second request. The [update ledger](tables/updates.csv) shows how successive zero replies reduce the conditional takeoff branch count from five to four and then three. G counts only three guaranteed branches in the incomplete model. For landing the established count increases from 79 through 82 to 85. The [event-set decisions](data/K/brake_combinations.csv) agree across all four completions, even though exact responses can differ.

### Applicability and selective requests

The dual-channel study combines 16 states with 16 design interpretations. Of 256 exact-state questions, 224 can be answered directly. The remaining 32 use design replies. Including event-set questions gives 448 direct decisions out of 512. The program checked 32 connection entries and read 16 usage permissions only for connected inputs. This required 48 entries across the grouped trials, compared with 64 for complete retrieval. The measure is a count of entries read.

[Figure 12 data](figures/gear/paths.csv) follow the general valve output through the extension circuit. Both interpretations of the shared low-drive response are retained. With pressure available and both drives high, sustained zero output at either valve gives one of two single-event minimal cut sets. The [applicability table](tables/table11_applicability.csv) records the local rule exclusions.

The [five-model check](tables/five_models.csv) comprises 336 states paired with designs in 1,328 ways. Its three observation choices yield 3,984 output comparisons and 1,008 checks of variation across designs. The affected counts for the dual channel are 2, 3 and 4. For the 32-state gear model they are 3, 5 and 5. Adding sustained transmission gives 7, 9 and 9 over 72 states. Each brake goal contributes the counts reported in Table 10. The [joint check](data/J_check/check_joint.csv) instead covers both brake goals with the 32-state gear case. Its 248 states give 928 pairs and 2,784 observation comparisons. There are 744 initial determinations. Neither population can be added to the other.

### Control system and display order

[Table 12](tables/table12.csv) distinguishes misleading output (FC1) from loss of output (FC2). With the open mapping each has 8,420 unresolved states. Adding supply 4 failure to any of the 842 FC1 hits leaves an unresolved result. Consequently 9,262 FC1 event sets remain unresolved. Under the supplemental mapping the 842 FC1 states give 17 branches but no sufficient positive event set. With other devices healthy, expanding the alternatives in the 17 branches gives [34 minimal fault combinations](data/control/FC1_exact_minima.csv), one of order two and 33 of order three. These counts agree by order with the injection study in the working copy. In each case, adding the loss of supply 4 prevents FC1. FC2 has 8,420 hits and 51 branches. Projection yields 102 minimal cut sets, three of order two and 99 of order three.

Figure 13 shows the [components](figures/control/figure13_nodes.csv) and [connections](figures/control/figure13_edges.csv) of the control system. The [two gate levels](figures/control/figure14_relations.csv) in the partial fault tree in Figure 14 serve only as a post hoc check of FC2. Under the supplemental mapping the FC2 condition requires an invalid vote and an invalid backup input at the switch. Loss of backup power or internal failure of the backup computer accounts for the latter. A wrong computation has its own state. Both gates agree with the original wiring model in all 10,368 states under this [interface interpretation](docs/control.md).

[Figure 15](figures/control/figure15.csv) compares the two wiring configurations. Only the engine driving power supply 3 changes, from engine 2 to engine 1. For each target $y$, define $\chi=y\land P$, where $P$ requires healthy computer 3 with zero power, its output `no_data` and the vote `data_ko`. Compare $y$ on the same state key. Count a process-only change when both outcomes hold and the two values of $\chi$ differ. FC1 changes in 12 states with 60 further process-only changes. FC2 changes in 120 states, 60 each way. A further 600 differ in process only, 300 each way. The two FC2 cut-set lists share 81 members. Each has 21 unique members. The restored configuration recovers the original outcomes and memberships.

Figure 16 illustrates two of the [20 display failure sequences](figures/figure16.csv). Four of the 20 sequences result in loss of the engine and warning display (EWD) format. If the left outboard display fails first, the left inboard display takes over the primary flight display. The EWD format is then lost when the center display fails. In the reverse order, the left inboard display takes over the EWD and retains it after the left outboard display fails.

### Aggregate checks

[Table 13](tables/table13.csv) counts 128,233 model records. Of these, 31,511 meet their targets and 45,796 establish the opposite. The 50,926 unresolved cases remain separate. The generated union covers the 31,511 hits without a false positive on the 77,307 determinate rows. Removing any of the 328 branches loses at least one hit. Of 1,129 individual guard relaxations, 1,013 admit a definite contrary state. The remaining 116 admit unresolved states only. These tests establish neither global minimum size nor necessity of every literal.

## S5. Reproduction and limits

Run the following commands from the repository root with a fresh output directory for each command. See the [execution notes](environment/README.md) for interpreter versions. The first rebuilds the control example. The second audits the saved records. The last reconstructs the declared local computations.

~~~text
python -X utf8 -B run.py example --case control --out output_control
python -X utf8 -B run.py verify --out output_verify
python -X utf8 -B run.py reproduce --out output_full
~~~

In each new directory inspect `run.json` and `differences.csv`. The full run writes the claim decisions to `output_full/claims.csv`. The [evidence index](coverage.csv) lists the current manuscript's figure and table numbers under `submission_label`. It also indexes supplementary checks. In particular, `H.12` concerns a separate automatic command observation outside the 32 models in Table 13.

The archived port comparisons use separately produced records based on shared design information. Two display variants originally lacked intermediate fields in their references. For each of their 486 state keys the comparison joins the corresponding stage record. The [join log](data/stage_supplement.csv) preserves these cases. The resulting checks cover 1,660,979 supplied port values. The knowledge runs reuse saved forward checks for comparison. In the [six reference samples](data/control/sample_fields.csv), the settled outcomes agree under the supplemental interpretation. Eleven intermediate fields differ from the working copy. These comparisons do not establish agreement of the complete traces. The comparison of printed cut-set members covers only seven of the 102 FC2 sets. Individual matching for the other 95 remains unavailable.

The [source notes](docs/sources.md) identify the working editions. Independent agreement with the published edition of reference [4] remains unconfirmed. These calculations test consequences of declared finite models. They cannot establish actual aircraft performance or certify fault coverage beyond those models.
