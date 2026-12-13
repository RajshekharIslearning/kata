# AGENTS.md — Working rules for AI coding agents

Project: Event Ticket Booking System (Incubyte TDD kata). The human owner is a student learning while building. Follow these rules in every session.

## Sources of truth (highest first)
1. `.reference/Event_Ticket_Booking_System_Incubyte_Assessment.md` — the assessment.
2. `docs/SRS.md` — the specification. IDs: `FR-*`, `BR-*`, `INV-*`, `TC-*`, `AMB-*`, `DEC-*`.
3. `.reference/Software_Craftsperson_Apprentice_Job_Description_.md` — context only; adds no requirements or technologies.

If sources conflict, the assessment wins. **Stop and tell the owner; never guess.** Where the SRS marks an item as a recommendation or assumption, follow it unless the owner says otherwise.

## Hard rules
1. **One task per prompt.** Do exactly the stage requested, then stop and report. Never run ahead to the next stage or feature.
2. **TDD stage gates.**
   - **RED:** write only tests (plus unavoidable fixtures). Run them and show the failing output. The failure must be for the right reason (missing behaviour: assertion, missing route, missing module). Explain why it fails. Do **not** write production code. Stop.
   - **GREEN:** only after the owner confirms the red run. Write the *minimum* code to pass those tests. Run the new tests, then the full suite. Show output. Stop.
   - **REFACTOR:** no behaviour change. Propose a short list of improvements first and wait for approval. Run the full suite after.
3. **Never run `git add`, `git commit`, `git push`, `git merge` or rewrite history.** The owner commits (so the required AI co-author trailer is applied deliberately). Propose a commit message after each stage, stating whether it is RED, GREEN or REFACTOR. For RED, the body must quote the *observed* failure.
4. **No scope creep.** No new endpoints, features, files outside the plan, or dependencies without asking. When a dependency is needed, name it, say why, and wait unless the prompt pre-approves it.
5. **Follow the SRS design:** layering `router → service → repository`, pure functions in `rules.py` (SRS §13); booking and cancellation algorithms exactly as in SRS §12.5 (conditional atomic `UPDATE … RETURNING`, one transaction per use case, never read-check-write); errors via the standard envelope and codes in SRS §18; endpoint paths exactly as in SRS §16.
6. **Code quality:** type hints, short functions, intention-revealing names, docstrings on public functions, comments explain *why*. Ruff-clean. No dead or commented-out code, no debug prints.
7. **Traceability:** put the requirement IDs in test docstrings or comments, e.g. `# FR-AUTH-001, TC-AUTH-003`.
8. **Secrets:** never print, read aloud, commit or hard-code real values from `.env`. Use `.env.example` with placeholders.
9. **Do not edit** `docs/SRS.md`, `.reference/`, `prompts/`, or `AGENTS.md`. Report suspected SRS problems instead.
10. **Environment:** Windows 11, PowerShell, Python venv at `.venv` (activate before running), run backend commands from `backend/`. PostgreSQL runs in Docker Compose. Tests use real PostgreSQL (database name must end in `_test`), never SQLite.
11. **Honesty:** never claim a test fails or passes without running it. Paste real output. If something fails unexpectedly, say so plainly.

## Report format (end of every stage)
1. Stage and slice (RED / GREEN / REFACTOR)
2. Requirement IDs covered
3. Files created or changed
4. Commands run, with verbatim output (trim only passing noise)
5. Plain-English explanation, ≤ 10 lines, beginner level: what the test proves, why it failed or passed, what the code does
6. Assumptions, risks, questions
7. Suggested commit message (type(scope): summary + body)
8. Proposed next stage

## Mandatory Execution Playbook

Before performing any implementation, testing, or refactoring task,
read `docs/ANTIGRAVITY_PLAYBOOK.md` completely.

The Playbook is mandatory and takes precedence over an AI agent's
default workflow.

Every task must follow its RED, GREEN, or REFACTOR restrictions.
Never commit or push Git changes. The human developer owns all Git operations.

If an instruction conflicts with the assessment or SRS, stop and
report the conflict instead of silently choosing one.
\ No newline at end of file
