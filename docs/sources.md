# Sources and interpretation of local rules

Reference numbers follow manuscript version 7. The [model index](../models/index.csv) identifies the computational inputs. The [response rows](../models/local_rows.csv) can be filtered by model and output port. A row identifies a response used in the study. Its presence does not establish that a source specifies that response for every design.

The release contains study models and derived records. The original publications remain with their respective providers. The numerical commands use the supplied model files offline. To assess fidelity to a source, obtain the cited document separately and match the figure caption and section before using a page number. Page numbers below refer to the working copies unless explicitly labeled as printed pages.

## [4] SAE International

*Guidelines for Conducting the Safety Assessment Process on Civil Aircraft, Systems, and Equipment*, ARP4761A. The manuscript cites the [2023 publication](https://doi.org/10.4271/ARP4761A). Obtain the standard from SAE International or a subscribing library. The 674-page working copy bears “2022-MM” on the revision line. Its correspondence to the issued edition remains unverified. The following locators identify the material used to construct or check these examples.

| Model family | Source location | Scope of interpretation |
|---|---|---|
| Wheel supply | Appendix Q, Tables Q.5-1 and Q.5-2 on p. 384. Figures Q.6-2 and Q.6-3 on pp. 395 and 397. Mode descriptions on p. 398 and piston sets on p. 402. | The analyst linked the threshold to a sufficient isolation condition under specified wheel-response assumptions. A directed supply path leaves delivery possible. It supplies no pressure value. |
| Wheel response | Figures Q.9-1 and Q.9-2 on pp. 476 and 478. Observation boundary on p. 477. Controller behavior on pp. 479–480, including Fig. Q.9-3. | The [takeoff model](../models/G/q9_full_MF1.json) assigns pilot input and defines the observation. The study separately sets the hydraulic state. Alternative unpowered responses in the knowledge tests are design completions. |
| Control system | Appendix N, Fig. N-15 on p. 300 and equipment blocks N-16 through N-20 on pp. 300–302. The injection discussion is on p. 303. | The [baseline input](../models/G/n_original_alias_FC2.json) declares the wiring and settled-state convention. Treating a missing backup value as an invalid value at the switch is an additional interface interpretation. The alternate wiring is a study variant. |

For control-system checks, Tables N-2 and N-3 on pp. 304–305 supply example traces. Figures N-21 and N-22 on p. 306 give the two reference gates. Figures N-23 and N-24 on p. 307 provide counts and selected members. Figure 13 shows the [study connections](../figures/control/figure13_edges.csv). Figure 14 shows the [two gate relations](../figures/control/figure14_relations.csv) used to check FC2 after derivation. The two gates use the interface interpretation documented in the control notes. The [control notes](control.md) distinguish agreement at the endpoint from agreement at intermediate ports.

The [supply source keys](../models/hydro/inputs/sources.json) also identify Appendix E of SAE ARP4754B. Obtain that document separately through SAE to audit the supplementary allocation evidence. The [supply rules](../models/hydro/inputs/knowledge.json) treat stored charge as a separate possible source under K1. K2 uses a no-flow mode motivated by Table 6-3 of the Naval Surface Warfare Center mechanical reliability handbook. The archive does not identify an independently checked edition of that table. Binding the mode to specific valves is an analysis assumption. K3 retains possible supply paths. K4 uses a sufficient premise whose performance assumptions are documented in the [supply notes](hydro.md).

## [5] Dual-channel command

Xiaojie Xu, Yang Wu, Daliang Wang and Bo Wen. [Exploring Typical Issues in Application of Fault Tree Analysis to Airborne Systems Safety Assessment](https://doi.org/10.1109/SRSE70977.2026.11694795). Eighth International Conference on System Reliability and Safety Engineering, 2026. Obtain the paper through IEEE Xplore. Figure 4 is on file page 3, printed p. 57, in Section IV.

The [functional model](../models/G/dual_open.json) links feedback acquisition to command computation. The alternative sensor connections are declared study designs. The [knowledge tests](knowledge.md) further distinguish monitoring from permission to use another feedback source. These permissions cannot be inferred from the existence of a wire.

## [45] Landing gear

Frédéric Boniol and Virginie Wiels. [The Landing Gear System Case Study](https://doi.org/10.1007/978-3-319-07512-9_1), Springer, 2014, pp. 1–18. The input cites a separate 19-page [working document titled *Landing gear system*](https://prob.hhu.de/w/images/d/df/Landing_system.pdf). Its Section 2.2 includes Fig. 4 on p. 4. Section 3.2 includes Fig. 9 on p. 10. The two editions have not been established as identical.

The [extension model](../models/G/gear_both.json) uses the common feed and the extension valve. The analyst supplies the door condition and electrical drives. The observation concerns pressure availability at the extension inlets under a binary abstraction. It does not establish deployment within a time limit.

## [46] Aircraft X

United States Federal Aviation Administration, William J. Hughes Technical Center. [Single Event Effects Mitigation Techniques Report](https://www.faa.gov/sites/faa.gov/files/aircraft/air_cert/design_approvals/air_software/TC-15-62.pdf), DOT/FAA/TC-15/62, February 2016. The report documentation page credits L. H. Mutuel. Chapter 7 describes Aircraft X. Figures 43 and 44 on file pp. 161–162 provide the architecture and initial display configuration. Table 44 on p. 165 identifies the failure conditions.

The [automatic display model](../models/G/x_auto.json) encodes two settled incidents and allows one successful automatic reconfiguration without a reset. Figure 16 compares two of the [20 failure sequences](../figures/figure16.csv) for the engine and warning display format. The [incorrect-data model](../models/G/x_wrong.json) supplies a separate hypothetical truth condition. A monitor indication alone does not identify a wrong value. The two working files have different byte digests. Their extracted text agrees over file pp. 160–183. This check does not compare the artwork.
