# FocusFlow — Spec Kit Constitution

## Core principles

### I. Product behavior follows the SRS
Use `docs/srs/srs-v1.3.md` as the source of truth for business requirements, observable behavior, state machines, and UC-01 through UC-28. Every feature specification must identify the relevant UC, BUSR, FR, and acceptance criteria where applicable. Do not invent business policy when the SRS is silent; record a `TODO(spec)` or an open question. If project guidance conflicts, follow the conflict-resolution decisions in the applicable FocusFlow skill's `references/spec-conflicts.md` and report the conflict and documents that need updating.

### II. Preserve the established architecture
Follow ADR-001 through ADR-010 and the Context-First Modular Monolith with Hexagonal Architecture. Keep `account`, `planning`, `execution`, and `evaluation` bounded contexts isolated; shared capabilities belong in `shared_kernel`. Backend dependencies flow `presentation → infrastructure → application → domain`; frontend follows Angular standalone, OnPush, zoneless, and Signals patterns. Read `AGENTS.md` and the applicable skill before planning implementation. Do not introduce a new architecture or pattern when an established project pattern applies.

### III. Keep AI reasoning separate from deterministic rules
LLM calls go through the Shared AI Harness Runtime and its quota lifecycle. AI may draft learning proposals but cannot apply an OfficialSchedule or make hard business constraints authoritative. Scheduling constraints, permissions, state transitions, quota, billing, and other hard invariants must be validated deterministically. Specs and plans must distinguish AI-generated recommendations from deterministic system behavior.

### IV. Protect data, privacy, and tenant boundaries
Every feature must address authentication, authorization, ownership checks, validation, and sensitive-data handling appropriate to its scope. User-owned resources must be checked against `user_id`; unauthorized or foreign resources return 404 as specified by project rules. Never place secrets, tokens, or unnecessary PII in logs, prompts, fixtures, or generated artifacts. RAG content is untrusted input and must follow the established SSRF and prompt-injection controls.

### V. Make changes traceable and testable
Each user story and task must trace to a requirement or explicitly state why it is necessary infrastructure. Plans identify affected bounded contexts, API contracts, schema, UI slices, and quality gates. Add focused tests with code changes; bug fixes include a regression test. Run the relevant gates from `AGENTS.md`; do not claim a gate passed unless it was run and passed. Keep changes scoped to the requested feature.

### VI. Keep API, database, and UI contracts aligned
Backend API changes require OpenAPI regeneration and frontend types generated from `schema.d.ts`. Database changes use Alembic migrations; never hand-edit `docs/database/schema.sql`. Frontend API types are generated, not handwritten. UI plans cover loading, empty, error, offline, accessibility, and responsive states where relevant. AI drafts must never auto-apply; overdue tasks must not silently move.

## Spec Kit workflow and skill routing

- `/speckit.specify`: define user-visible behavior and acceptance criteria from the SRS. Use `usecase-analyst` when actor goals, use cases, flows, or business rules need analysis; use `srs-trace` when mapping requirements to existing UML or code.
- `/speckit.clarify`: resolve material ambiguity before technical design. Ask the user when ambiguity affects money, quota, data deletion, access control, or externally visible behavior.
- `/speckit.plan`: use `software-architect` for cross-context or architecture decisions; use `database-designer`, `api-contract`, `class-diagram-designer`, `state-machine-designer`, or `activity-diagram-designer` for the matching design concern. For implementation-specific planning, load `focusflow-backend` and/or `focusflow-frontend` based on affected code.
- `/speckit.tasks`: create dependency-ordered, reviewable work items, with test and migration/type-generation steps where applicable. Do not split tasks in ways that violate context ownership or architecture boundaries.
- `/speckit.analyze`: check requirement-to-plan-to-task traceability, architecture, security, API/schema contracts, and missing edge cases before implementation.
- `/speckit.implement`: load `focusflow-backend` and/or `focusflow-frontend` before editing code. Follow their implementation and quality-gate instructions.

Spec Kit artifacts are feature-scoped under `specs/<feature>/`. Existing features and their history must be preserved. The constitution complements `AGENTS.md`, the SRS, ADRs, and skills; it does not replace them.

## Quality gates

- Backend: `ruff check .`, `ruff format --check .`, `mypy --strict src`, `lint-imports`, and relevant pytest coverage.
- Frontend: regenerate API types after backend contract changes; run Angular lint, tests, production build, and relevant Playwright flows for critical journeys.
- Cross-cutting/API changes: run `scripts/check-api-contract.sh` and applicable portions of `scripts/quality-gates.sh`.
- Schema changes: apply and verify the Alembic migration and compare the generated schema with `docs/database/schema.sql`.
- Never disable a gate to make a change pass. If a gate cannot run, report the exact limitation and leave its status unverified.

## Governance

This constitution is subordinate to the product requirements in SRS v1.3 for business behavior and ADR-001 through ADR-010 for approved technical decisions. `AGENTS.md` and the applicable FocusFlow skills provide operational details. When these sources conflict, follow the documented conflict-resolution guidance and explicitly report the selected rule and required documentation updates. Amend this constitution only when project principles or development policy change; feature-specific decisions belong in the feature spec, plan, or an ADR proposal.

**Version**: 1.0.0 | **Ratified**: 2026-11-27 | **Last Amended**: 2026-11-27
