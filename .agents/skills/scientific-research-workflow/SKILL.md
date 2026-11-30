---
name: scientific-research-workflow
description: Drive bounded scientific research discovery, synthesis, evidence review, gap identification, topic selection, and experimental design with stage gates and traceable decisions. Use for research brainstorming or proposal work; do not use it to silently choose a topic or assert novelty.
---

# Scientific Research Workflow

Use this skill to turn an open-ended research discussion into a traceable, evidence-led path without treating more discussion as progress.

## Operating contract

- Preserve the source record. Separate participant statements, facilitator/mentor hypotheses, verified evidence, and unknowns. Never turn a conversational claim into a scientific fact.
- Treat each research direction as independent until evidence supports transfer. In particular, do not assume two products or domains must share an engine, dataset, method, or topic.
- A stage may recommend a decision; topic selection and baseline closure require an explicit user decision.
- New ideas go to the **Research Backlog** unless they invalidate the current stage gate. Do not restart an earlier stage merely because an adjacent idea is interesting.
- Use primary sources for novelty and technical claims. State what was actually checked and what remains unverified.

## Stage-gated workflow

| Stage | Required output | Exit gate | Stop condition |
| --- | --- | --- | --- |
| 1. Research initiation | Purpose, scope, stakeholders, non-goals, decision owner | Scope is sufficient to explore safely | Ask one focused question only if a high-risk boundary is unknown. |
| 2. Structured brainstorming | Claim ledger, trade-offs, alternatives, assumptions, Research Backlog | Ideas are classified and no unanswered question blocks synthesis | Do not choose a topic, method, or architecture here. |
| 3. Brainstorming exit review | PASS / PASS WITH CONDITIONS / NOT READY plus conditions | Pass only when problem space, risks, alternatives, and open questions are visible | Do not claim novelty or close a baseline. |
| 4. Research synthesis | Candidate problem statements, concept map, falsifiable hypotheses, measurement candidates | Each candidate has an observable outcome and boundary | **Budget: 2 sessions.** Additional session only for material new evidence and a recorded decision. |
| 5. Literature review | Search protocol, source table, evidence ledger, limits | Primary sources cover each candidate claim and plausible nearest work | **Budget: 3 sessions.** Do not infer novelty from search snippets or secondary summaries. |
| 6. Gap identification | Claim–evidence–gap matrix and competing explanations | Gap is specific, evidence-backed, and feasible to test | **Budget: 3 sessions.** “No gap found” is a valid result. |
| 7. Topic selection | Options, decision criteria, recommendation, decision log | User explicitly selects or defers a topic | **Budget: 2 sessions.** Never select on the user's behalf. |
| 8. Research design | Research questions, hypotheses, comparator/baselines, outcomes, data, ethics and analysis plan | Feasibility and ethics review pass | Stop and request direction if data access, consent, cost, or safety authority is absent. |
| 9. Experimentation | Protocol, implementation record, run log, deviations | Results are reproducible enough for analysis | Stop on safety/ethics breach or invalidated measurement; record rather than conceal deviations. |
| 10. Scientific validation | Robustness checks, threats-to-validity assessment, result-to-claim trace | Claims match evidence strength | Do not generalize beyond sample, domain, or design. |
| 11. Publication | Traceable narrative, citations, limitations, artifacts | Every material claim traces to evidence | Never write certainty stronger than the evidence. |

Read [the reusable templates and gate criteria](references/research-artifacts.md) when creating a ledger, evidence review, exit review, or study design.

## Bounded-session rule

The session budgets in stages 4–7 are recommendations by default: Synthesis **2**, Literature Review **3**, Gap Identification **3**, Topic Selection **2**. Before exceeding one, record:

1. the new evidence or unresolved decision that materially changes the outcome;
2. why the existing artifact cannot accommodate it; and
3. the explicit decision to extend, including the new limit.

If none applies, package the remaining idea in the Research Backlog and advance to the next gate.

## Source, novelty, and ethics checks

Before claiming a gap, novelty, effectiveness, causation, or generalization:

1. locate and read the primary source where possible; capture stable citation details, scope, method, metrics, limitations, and direct relevance;
2. compare the proposed claim with the nearest work instead of relying on keywords alone;
3. distinguish observation, correlation, causal effect, and generalization;
4. define participants, data minimization, consent, opt-out, risk level, human approval boundaries, monitoring, and rollback; and
5. check feasibility: available data, suitable baseline, outcome validity, evaluation horizon, time, cost, and reproducibility.

Use `unverified`, not “novel,” when the evidence review is incomplete. Treat a negative literature result or an infeasible experiment as valuable evidence for narrowing scope.
