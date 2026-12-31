# LeadRank design decisions

Review copy · 31 December 2026 · applies to [requirements v0.2](REQUIREMENTS.md). The owner has not approved the new proposals. IDs here are stable so review comments can name the decision without editing several documents. The choices below explain the defaults used in the other drafts.

## Existing constraints

See [requirements](REQUIREMENTS.md) §§1, 6, 8 and 11–16. A4 and A5 appear both in the rules and in the open items. Keep the stated retention and fixed-end policies pending owner confirmation. A6 limits real password reset delivery to the project owner before domain verification.

## Choices for owner review

| ID | Proposed choice | Consequence and alternative | Resolve by |
|---|---|---|---|
| D01 | Use UCI bank-additional-full, preserve order and reserve the final 15% before label analysis | Implemented in P1. Retain the ordered 60/10/15/15 split. The development profile excludes the holdout. [Evidence](DATA_QUALITY_REPORT.md) | P1 complete |
| D02 | Ship A by default. B is research-only until each extra field has evidence at scoring time | May sacrifice lift. A verified planned-contact feed could change eligibility for a future version | P2 |
| D03 | Use complete groups for batch metrics and report tails separately. Break exact model ties by simplicity, select calibration by validation log loss | Small differences remain uncertain. Partial batches would change the weighting | P2 |
| D04 | Reject structural file errors. Exclude every occurrence of a duplicate and permit a reviewed subset of valid leads | More usable than rejecting a whole file. Require an explicit exclusion count before acceptance | P6 |
| D05 | Use a single BDT scenario per campaign, integer paisa and round displayed estimates half up | No currency conversion. Reject a correction that would overdraw the budget | P6 |
| D06 | Use campaign-local dates inclusive of start, exclusive of start plus duration. Retries use the occurrence date | Delayed entry can make a retry due immediately. Future reachable retries keep a campaign open | P7 |
| D07 | Keep list slots consumed after release. Block archiving with holds. Corrections apply to the latest listing only | No replacement list. Earlier history corrections need a separate reconciliation design | P7 |
| D08 | Pending estimate covers distinct unresolved listed customers who have a hold or a feasible retry | Show unlisted reach as a separate forecast. Do not imply a failed call is a negative label | P8 |
| D09 | Test a streaming first-party routing path for 10 MB before finalizing hosted upload transport | P0 uses local PostgreSQL and a local health proxy. Verify hosted transport before hosted release. If the first-party path fails, evaluate a scoped direct upload and preserve FR-06 | P10.2 |
| D10 | Save scenario inputs and aggregate results with model version, independent of customer rows | Historical aggregates survive the 90-day purge. Recalculation needs a live ranking | P8 |
| D11 | Limit individual explanations to the pinned version available to the process | Old rankings stay readable. Returning an explicit unavailable state avoids explaining with another model | P4 |
| D12 | Preserve anonymous aggregate audit references after account removal for at most 180 days | Remove identifying links on deletion. Confirm this interpretation of A4 before release | P5 |
| D13 | Only one outstanding list item per lead. Require revision checks on corrections and exact replay detection | Stale retries cannot undo a later correction. Bulk row errors do not discard good rows | P7 |

## Three decisions with user-visible consequences

- **D07 and FR-15.** The approved requirement does not limit corrections to the latest assignment. The proposal narrows that behaviour. If a second call already exists, changing the first outcome to Subscribed could invalidate the second call. An alternative is to keep actual later calls and charges, recompute eligibility and flag the historical inconsistency for review. Choose the policy before implementing edits.
- **D08 and FR-19.** A customer with a released first assignment is back in the uncontacted queue. This proposal omits them from the pending probability sum while still counting them as ever listed for coverage. Confirm that the UI should show these distinct populations.
- **D09 and SEC-03.** A direct upload would change the normal proxy boundary. First measure a first-party route. If a separate transfer is needed, review how identity, file limits, expiry, replay and raw disposal will be enforced before approving that path.

## Recording a change

Implementation note, 1 January 2027. P6 uses D04's duplicate/exclusion review defaults and D05's integer-paisa representation for the local workflow. The owner authorized P6 implementation. This does not mark the proposals as separately approved. Their worked checks and local evidence are linked from the [P6 status](PROJECT_PLAN.md#task-sequence). D12 remains an owner-review item before release and D09 still requires hosted evidence.

Keep the ID, proposed alternative, date, owner decision, reasoning and affected requirement numbers together. On acceptance, update the linked contract and its tests in the same review. A change to approved scope needs an explicit requirements revision. Capture the split and selection rule before viewing model comparisons.

## Open risks

These are design risks, not observed incidents. See [the phase plan](PROJECT_PLAN.md) for sequencing.

| ID | Risk and affected requirement | How to resolve or contain it | Evidence needed to close |
|---|---|---|---|
| K01 · P10 | A function proxy can reject the 10 MB upload or large CSV response (FR-06/12) | Exercise the intended hosted route, including the multipart envelope, before release | Accepted boundary upload, rejected overflow and complete streamed export |
| K02 · P1 | Several UCI variants have different sentinels and columns (ML-02) | Require exact archive member, expected header and row count before splitting | Signed-off source manifest and quality report |
| K03 · P2 | Last-contact and macro fields may be unavailable when ranking (ML-03) | Keep B experimental under D02 | Timestamped provenance for every proposed operational feature |
| K04 · P3 | Roughly six validation batches give noisy comparisons (ML-16) | Report paired batch differences, range and sensitivity | Published batch table and uncertainty caveat |
| K05 · P4 | Model, parser and SHAP may exceed the proposed host memory budget | Measure the whole process under overlapping workloads. Bound chunk size and explanation concurrency | Peak memory, cold/warm timings and enforced workload policy |
| K06 · P5 | A6 limits email delivery before domain verification | Keep neutral UI and an owner-only delivery test | Verified domain and successful controlled reset to a second address before general delivery claims |
| K07 · P7 | An earlier correction can invalidate later attempts or debt (FR-15) | Review D05 and D07, preserve history on conflict | Owner decision and rollback tests for both conflicts |
| K08 · P9 | Observed conversion is selective and may have low coverage | Show denominator, coverage and cohort. Never present as population performance | Report with zero, partial and complete coverage |
| K09 · P10 | Request-triggered purge may be delayed during inactivity (§12) | Refuse expired reads even if physical cleanup is pending | Clock-controlled resume test and retention review |
| K10 · P10 | A4 and A5 are both open and described as rules | Confirm duration, deletion scope and pause handling in writing | Updated decision record before release |

For an observed defect add the first affected version, safe reproduction, expected and observed behaviour, impact, owner and regression evidence. Never paste a customer file into an issue.
