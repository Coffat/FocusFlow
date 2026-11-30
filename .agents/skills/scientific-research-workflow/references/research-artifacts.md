# Research artifacts and gate criteria

## Claim ledger

| ID | Claim | Kind | Source/owner | Evidence status | Decision impact |
| --- | --- | --- | --- | --- | --- |
| CL-01 | Example claim | user statement / mentor hypothesis / verified evidence | participant or citation | unverified / verified / contradicted | backlog, test, or reject |

Use this during brainstorming. A user statement expresses a value or preference; it is not automatically a testable scientific claim.

## Research Backlog

| ID | Question or idea | Why it matters | Stage | Trigger to pull in | Status |
| --- | --- | --- | --- | --- | --- |

Add ideas that are valuable but outside the current gate. Pull an item only when its trigger is met or the decision owner explicitly reprioritizes it.

## Brainstorming Exit Review

Record one of the following:

- **PASS:** problem space, alternatives, risks, hypotheses, and next evidence actions are clear.
- **PASS WITH CONDITIONS:** sufficient to synthesize, but explicit evidence/ethics/feasibility conditions remain before baseline or topic closure.
- **NOT READY:** identify the smallest missing question, then run one bounded follow-up session.

Minimum checklist: purpose; scope/non-goals; alternatives; known trade-offs; claim classification; research backlog; candidate measurements; safety and autonomy concerns; and explicit unknowns. The review is not a novelty review and cannot close a topic.

## Evidence and novelty ledger

| Claim under review | Primary source | Method/sample/domain | Findings and limitation | Similarity to candidate | Verification state |
| --- | --- | --- | --- | --- | --- |

For every source, record publication date, venue/preprint state, persistent identifier, and access date. Do not count a citation as support until the original source has been read sufficiently to establish what it actually evaluates.

## Gap matrix

| Candidate problem | What is already known | Specific missing evidence/capability | Closest counterexample | Feasible test | Verdict |
| --- | --- | --- | --- | --- | --- |

Reject a proposed gap when it is merely a new application name, a missing feature, an unverified search result, or a difference without a measurable consequence.

## Design and ethics record

| Item | Required decision |
| --- | --- |
| Research question | One answerable question, bounded by population/domain and timeframe |
| Hypothesis | Falsifiable expected relationship; include null or competing explanation |
| Baselines | Fair comparators and their configuration |
| Outcomes | Predefined primary outcome, secondary outcomes, and measurement validity |
| Analysis | Unit of analysis, missing-data handling, statistical/qualitative method, stopping rule |
| Participants/data | Access, inclusion/exclusion, minimum necessary fields, retention/deletion |
| Ethics | Consent, opt-out, deception (if any), sensitive-domain restriction, human oversight |
| Safety | Risk tier, guardrails, rollback, incident handling |
| Reproducibility | Versioned code/data permissions, seeds/configuration, artifact plan |

When a system adapts or experiments with people, distinguish a product feature from a study intervention. No autonomous policy change is permitted merely because a prior version performed better on an internal metric.
