# Design decisions

This record distinguishes accepted decisions, implementation defaults and open release questions under [requirements v0.2](REQUIREMENTS.md). IDs connect the rules, tests and release evidence. Changing an implementation default requires review of the affected contract and tests.

## Existing constraints

The [business rules](BUSINESS_RULES.md) define campaign behaviour. A4 and A5 describe current retention and calendar defaults but remain open for policy confirmation. A6 limits provider delivery to a controlled owner address until domain verification.

## Decision register

| ID | Decision or default | Rationale and trade-off | Status |
|---|---|---|---|
| D01 | Preserve UCI source order and reserve the final 15% before analysis | The [audit](DATA_QUALITY_REPORT.md) supports the 60/10/15/15 split and excludes final outcomes. | Frozen in P1 |
| D02 | Use pre-call Set A as the operational feature pool. Keep B research-only. | The selected [eight-field subset](MODEL_CARD.md#model-and-inputs) excludes age and marital status. Additional fields require timestamped availability. | Implementation default |
| D03 | Use complete groups for batch metrics and report tails separately. Break exact model ties by simplicity, select calibration by validation log loss | Small differences remain uncertain. Partial batches would change the weighting | Implementation default |
| D04 | Reject structural file errors. Exclude every occurrence of a duplicate and permit a reviewed subset of valid leads | More usable than rejecting a whole file. Require an explicit exclusion count before acceptance | Implementation default |
| D05 | Use a single BDT scenario per campaign, integer paisa and round displayed estimates half up | No currency conversion. Reject a correction that would overdraw the budget | Implementation default |
| D06 | Use campaign-local dates inclusive of start, exclusive of start plus duration. Retries use the occurrence date | Delayed entry can make a retry due immediately. Future reachable retries keep a campaign open | Implementation default |
| D07 | Keep used slots after release and block archiving with holds. Allow historical corrections. | Retain later calls and charges. Recompute eligibility and flag conflicts. | Correction accepted · 1 Jan 2027 |
| D08 | Separate pending and released leads. Count any effective subscription once. | A contradictory history still requires review. Avoid double counting in reports. | Accepted · 1 Jan 2027 |
| D09 | Verify the hosted upload and download route at the full file limit. | Local proxy checks passed. Any direct transfer requires a separate security review. | Hosted verification open |
| D10 | Save scenario inputs and aggregate results with model version, independent of customer rows | Historical aggregates survive the 90-day purge. Recalculation needs a live ranking | Implementation default |
| D11 | Limit individual explanations to the pinned version available to the process | Old rankings stay readable. Returning an explicit unavailable state avoids explaining with another model | Implementation default |
| D12 | Preserve anonymous aggregate audit references after account removal for at most 180 days | Remove identifying links on deletion. Confirm this interpretation of A4 before release | Policy review open |
| D13 | Only one outstanding list item per lead. Require revision checks on corrections and exact replay detection | Stale retries cannot undo a later correction. Bulk row errors do not discard good rows | Implementation default |

## Three decisions with user-visible consequences

- **D07 · FR-15.** On 1 January 2027 the correction policy rejected a latest-assignment-only restriction. Earlier assignments remain editable. [Settlement and correction](BUSINESS_RULES.md#settlement-and-correction) describes the ledger and history rules.
- **D08 · FR-19.** The decision on 1 January 2027 retained ever-listed coverage for released customers and separated them from pending estimates. A superseded revision contributes no effective outcome. [Reporting populations](BUSINESS_RULES.md#estimates) govern the dashboard and pinned reports.
- **D09 · SEC-03.** The [local boundary test](TEST_PLAN.md#p10-local-evidence) covers the application proxy. A different upload path would need identity, expiry, replay, disposal and file-size checks at the new boundary.

## Recording a change

On 1 January 2027, P6 implemented the D04 exclusion workflow and D05 monetary representation. On 2 January 2027, P9 applied D08 to report snapshots and introduced unvalidated drift prompts. P10 enforced expiry on reads and bounded physical cleanup. The [outstanding gates](RELEASE_NOTES.md#outstanding-gates) include D12, A4, A5 and hosted backup expiry.

Keep the ID, date, alternatives, rationale and affected requirements with each decision. Update the owning contract and regression checks together. Changes to approved scope require a requirements revision.

## Open risks

This register tracks the original risks and their closure criteria. The [phase summary](PROJECT_PLAN.md#task-sequence) links to completed checks. Hosted risks remain open until verified in that environment.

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
