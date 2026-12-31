---
name: testing-and-security
description: "Design or execute scoped LeadRank verification, security, CI or release-readiness checks. Use for test evidence and control coverage."
---

# Verification and security

Start from [test IDs](../../../docs/TEST_PLAN.md), [security controls](../../../docs/SYSTEM_ARCHITECTURE.md#security) and the [deployment checklist](../../../docs/SYSTEM_ARCHITECTURE.md#deployment).

1. Map the requested behaviour to one independent expected result and the cheapest layer able to prove it. Change one boundary at a time and record fixture, clock, environment and teardown.
2. Use synthetic owner and demo accounts to verify allowed and denied operations. Check recovery, session revocation, CSRF, nested resources, exports, log redaction and retention only in authorized test contexts.
3. For concurrency, coordinate independent database connections and inspect committed counters and rows. For performance, separate startup and steady-state samples, peak memory and boundary cases. Stop on unsafe load.
4. For CI and release, distinguish isolated jobs from credentialed operations. Check required evidence, redaction, artifact compatibility, smoke results and rollback target without promoting a build during review.

**Return** a test matrix with observed, failed and untested results, reproducible safe fixtures, gaps and impact on release readiness.

[Verification](../../../docs/TEST_PLAN.md) · S01–S04, O01 and affected feature cases.
