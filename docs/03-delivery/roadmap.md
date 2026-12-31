# Agile delivery roadmap

PRD estimate: eight three-working-day mini-sprints, 24 working days. This is relative and capacity-free, not a calendar commitment. Confirm team, deadline and hardware; re-estimate after Sprint 1.

## Operating rhythm

Plan one outcome and capacity; review state daily; refine dependencies mid-sprint; demo acceptance evidence; retrospect with one owned improvement. Link each issue and PR to FR/NFR, tests and evidence. Carry incomplete items with reason.

## Sprint goals and exit gates

| Sprint | Goal | Core scope | Exit gate |
|---|---|---|---|
| S1 Foundation | v0.1.0 reproducible skeleton | Resolve scope, stack, license; repo, schemas, CI; CPU/GPU feasibility; one model smoke | Clean checkout builds; valid one-model result; record decisions and re-estimate |
| S2 Detection slice | v0.2.0 image through gateway | Detection service, registry, upload validation, first UI, contract/unit tests | Gateway returns annotated detection; invalid media rejected correctly |
| S3 Three tasks | v0.3.0 segmentation and pose | Add services, schemas, concurrent fan-out, aggregation and failure injection | Three tasks work individually/together; one failure preserves others |
| S4 Five tasks | v0.4.0 classification and OBB | Add services, metadata, OBB visualization and resource checks | All five pass individual and aggregate smoke |
| S5 Video and UI | v0.5.0 usable media workflow | Bounded decode, async jobs, artifacts, progress, comparison and JSON | Image/video flows reach visible terminal outcomes under approved limits |
| S6 Resilience | v0.6.0 hardened Compose | Network, health, limits, timeout, queue, cleanup, crash/restart tests | Clean launch and partial success/overload verified |
| S7 Evidence | v0.7.0 evaluation and load reports | Five datasets/evaluations, benchmark matrix, profiling, three failure analyses | Reproducible measured evidence and limitations recorded |
| S8 Release | v1.0.0 handoff | Regression, fixes, docs, demo, packaging, release tag | Approved P0 gates pass; no open critical issue; traceability complete |

## Milestones

M0 feasibility; M1 five-model image MVP; M2 bounded video MVP; M3 resilient Compose deployment; M4 evaluation and release evidence.

The short sprint length may not fit integration and evaluation. Split scope or lengthen cadence based on observed throughput. Do not add P1/P2 while P0 delivery is at risk. At every sprint boundary update docs/00-governance/project-state.md and save docs/03-delivery/sprint-reports/S<n>.md from the template.
