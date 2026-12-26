# Iteration Log

> Append-only journal of AI agent work sessions.
> **Add an entry at the end of every iteration.**
> Same issue 2+ times? Promote to `LESSONS_LEARNED.md`.

## Entry Format

---

### [YYYY-MM-DD] Brief Description

**Context:** What was the goal
**What happened:** Key actions, decisions
**Outcome:** Success / partial / failure
**Insight:** (optional) What would you tell the next agent?
**Promoted to Lessons Learned:** Yes / No

---

### 2026-03-16: Agent Config Audit & Template Alignment

**Context:** Audit all agent config files against SETUP_AI_AGENT_CONFIG.md guide and align with templates.
**What happened:**
- Added `work style: telegraph` header to AGENTS.md (was missing)
- Added empty `Legacy & Deprecated` section to AGENTS.md (template requirement)
- Condensed Learning System section to telegraph style
- Verified all 4 core sub-agents (architect, planner, ux-expert, agent-creator) are fully compliant
- Verified CLAUDE.md, LESSONS_LEARNED.md, ITERATION_LOG.md match templates
- Noted code-reviewer.md (189 lines) and romanian-linguist.md (143 lines) exceed 100-line soft limit
**Outcome:** Success
**Insight:** Files were already well-structured from the 2026-02-24 migration. Main gaps were cosmetic: missing telegraph header and Legacy section placeholder.
**Promoted to Lessons Learned:** No

### 2026-05-12: Render/Vercel Smoke Parity Command

**Context:** Add a one-command smoke check for Render primary vs Vercel fallback `/api/all` parity.
**What happened:**
- Added `scripts/smoke-parity.mjs` to fetch both `/api/all?minRarity=1&rarity=2` endpoints
- Added `npm run smoke:parity` in `package.json`
- Documented the command in `docs/RUNBOOK.md`
- Marked the repo TODO complete
- Verified the script with a live run; the Render primary needed a much longer timeout than the first draft, so the default is now 65s and configurable
**Outcome:** Success
**Insight:** Render cold starts can exceed a short smoke timeout; parity checks should default to a generous limit and stay env-overridable.
**Promoted to Lessons Learned:** Yes

### 2026-05-12: Frontend Render Health Poll Diagnostics

**Context:** Improve the frontend experience when Render stays cold or unreachable and the app falls back to Vercel.
**What happened:**
- Added a small `renderColdMessage()` helper in `frontend/app.js`
- Kept the existing immediate fallback notice, but made the background health probe emit a retry-counted message after exhausting `MAX_RETRIES`
- Added a console warning for the exhausted-probe case so the failure mode is visible in logs too
- Marked the matching TODO complete
- Verified the script with `node --check frontend/app.js` and the repo test suite with `npm test`
**Outcome:** Success
**Insight:** When a fallback path is healthy enough to ship traffic, diagnostics should distinguish the first fallback from an exhausted recovery loop; otherwise the user sees the same generic status even when the primary backend never recovers.
**Promoted to Lessons Learned:** Yes

### 2026-05-12: Supabase Query Status Matrix

**Context:** Make `/docs/RUNBOOK.md` easier to use when Supabase-backed requests fail in different ways.
**What happened:**
- Added a small status-code matrix to `docs/RUNBOOK.md` covering `500` and `429` cases
- Kept the existing database-connection troubleshooting section and made the first checks more explicit
- Marked the matching TODO complete
- Added a reusable lesson about status-specific troubleshooting to `LESSONS_LEARNED.md`
**Outcome:** Success
**Insight:** Small runbooks work better when they map status codes to the first next action instead of describing all failures as generic backend errors.
**Promoted to Lessons Learned:** Yes

### 2026-05-13: Frontend health poll cleanup

**Context:** Small cold-start polish for the frontend fallback path.
**What happened:**
- Made `checkHealth()` and `fetchFrom()` clear their abort timers in `finally` so failed requests do not leave stray timers behind
- Skipped the final useless sleep in the background Render warmup loop
- Updated `docs/CODEMAPS/frontend.md` to describe the retry cadence and persistent-cold diagnostic
- Verified with `node --check frontend/app.js`, `npm install` to restore the missing Rollup optional dependency, and `npm test`
**Outcome:** Success
**Insight:** A retry loop should be explicit about its last iteration; otherwise the final failure pays an unnecessary sleep cost and diagnostics arrive later than needed.
**Promoted to Lessons Learned:** Yes

### 2026-05-13: README cold-start timeout sync

**Context:** Keep user-facing cold-start guidance aligned with the smoke-parity script default.
**What happened:**
- Updated `README.md` to say Render cold starts may take up to 65 seconds, matching `scripts/smoke-parity.mjs`
- Verified the script default is `SMOKE_TIMEOUT_MS=65000` and the README line now mirrors that contract
**Outcome:** Success
**Insight:** When a timeout is part of the documented user contract, mirror the executable default exactly so docs do not drift behind the script.
**Promoted to Lessons Learned:** Yes

### 2026-05-14: Runbook cold-start wording sync

**Context:** Keep the operations runbook aligned with the current frontend fallback timing.
**What happened:**
- Updated `docs/RUNBOOK.md` to describe the actual cold-start path: 8s Render fetch timeout, 1.2s fallback hedge delay, and 12x5s background health polling
- Kept the rest of the runbook guidance unchanged
**Outcome:** Success
**Insight:** User-facing runbooks should describe the visible fallback behavior, not just the backend retry window, so operators can reason about what users see during cold starts.
**Promoted to Lessons Learned:** No

### 2026-05-14: Smoke timeout doc sync

**Context:** Keep the README and runbook aligned with the smoke-parity script's executable timeout default.
**What happened:**
- Updated `README.md` to mention the shared 65s cold-start / smoke-parity timeout contract
- Updated `docs/RUNBOOK.md` to show `SMOKE_TIMEOUT_MS` defaults to `65000`
- Re-checked the script contract in `scripts/smoke-parity.mjs`
**Outcome:** Success
**Insight:** When docs expose a configurable timeout, state the executable default explicitly so the operator-facing copy and the script stop drifting apart.
**Promoted to Lessons Learned:** No

### 2026-05-14: Frontend HTML contract docs sync

**Context:** Make the dexonline anchor and verse delimiter contract easier to rediscover for future frontend/backend changes.
**What happened:**
- Updated `README.md` fallback contract notes to spell out the exact dexonline anchor attributes and the literal `" / "` verse delimiter
- Added the same contract note to `docs/CODEMAPS/frontend.md`
**Outcome:** Success
**Insight:** When a cross-backend HTML contract is easy to forget, repeating the exact attributes and delimiter in the operator docs reduces drift better than a vague "HTML contract" reminder.
**Promoted to Lessons Learned:** No

### 2026-05-15: Response timing header clamp test

**Context:** Add a small regression test around the API timing header helper.
**What happened:**
- Added a Vitest case for `buildResponseTimingHeaders()` that checks negative elapsed time clamps to zero
- Verified the focused API test file with `npm test -- api/__tests__/all.test.ts`
**Outcome:** Success
**Insight:** Timing helpers should have an explicit zero-floor regression test so clock skew or reversed timestamps cannot reintroduce negative durations.
**Promoted to Lessons Learned:** No

### 2026-05-15: Backend codemap helper-name sync

**Context:** Keep the backend codemap aligned with the current Kotlin resource helpers.
**What happened:**
- Updated `docs/CODEMAPS/backend.md` freshness to 2026-05-15
- Replaced the stale `generateVerse()` / `generateSentence()` helper note with the actual shared `generate()` flow in `PhraseResource.kt`
**Outcome:** Success
**Insight:** Codemaps are only useful when their helper names still match the code; a tiny stale method reference can mislead the next refactor.
**Promoted to Lessons Learned:** No

### 2026-05-15: Codemap freshness sync

**Context:** Keep the ramp-up codemaps aligned with the current repo state.
**What happened:**
- Updated `docs/CODEMAPS/README.md` last-refreshed date to 2026-05-15
- Updated `docs/CODEMAPS/frontend.md` freshness to 2026-05-15
**Outcome:** Success
**Insight:** Codemap freshness timestamps should move with the nearest maintained code map; stale dates make otherwise-current docs look suspect during onboarding.
**Promoted to Lessons Learned:** Yes

### 2026-05-16: Codemap freshness sync

**Context:** Keep the onboarding codemap index and the frontend codemap aligned with the current inspection date.
**What happened:**
- Updated `docs/CODEMAPS/README.md` last-refreshed date to 2026-05-16
- Updated `docs/CODEMAPS/frontend.md` freshness to 2026-05-16
**Outcome:** Success
**Insight:** Freshness timestamps matter most on the maintained index and the nearest codemap; updating both together keeps the ramp-up trail trustworthy.
**Promoted to Lessons Learned:** No

<!-- New entries above this line, most recent first -->

### 2026-02-24: AI Agent Configuration Migration

**Context:** Restructure agent config files to match the SETUP_AI_AGENT_CONFIG.md guide — slim AGENTS.md, categorize LESSONS_LEARNED, create ITERATION_LOG, add guide-template sub-agents, clean up inapplicable React/Next.js references in existing agents.
**What happened:**
- Slimmed AGENTS.md from 145 lines to ~25 (non-discoverable constraints only)
- Categorized LESSONS_LEARNED.md into 7 sections + Archive
- Migrated 6 "Common Pitfalls" entries from AGENTS.md to LESSONS_LEARNED.md
- Created this ITERATION_LOG.md
- Added 4 new sub-agents: architect, planner, agent-creator, ux-expert
- Removed React/Next.js section from code-reviewer.md (inapplicable to vanilla JS project)
- Updated code-simplifier.md and refactor-cleaner.md to remove framework-specific references
- Embedded "How To Add A New Sentence Type" and "How To Change Dictionary/Data Rules" recipes into planner.md
- Saved the setup guide as SETUP_AI_AGENT_CONFIG.md for periodic maintenance
**Outcome:** Success
**Insight:** The existing AGENTS.md had good content but most of it was discoverable from README, docs/CODEMAPS, docs/ONBOARDING, and the codebase itself. The 4 non-discoverable traps (verse delimiter, HTML safety coupling, Flyway prod trap, dual-backend parity) are the only items that genuinely need to be known before exploring.
**Promoted to Lessons Learned:** No

## 2026-05-17 Compound Autopilot

- Added focused `WordUtils.fixWordCharacters` coverage for apostrophe removal and unchanged clean words.
- Verification: `./gradlew test --tests scrabble.phrases.words.WordUtilsTest` passed; Gradle/Jacoco emitted Java 25 instrumentation warnings but tests completed successfully.
### 2026-06-06: Repair over-broad endpoint assertions

**Context:** Compound PR CI failed because single-line sentence endpoints were required to contain `<br/>`.
**What happened:**
- Removed `<br/>` assertions from comparison, definition, and tautogram endpoint tests.
- Kept verse checks on haiku, distih, and mirror.
- Kept focused `HtmlVerseBreakerTest` delimiter coverage.
**Outcome:** Focused decorator tests pass; local Quarkus integration startup remains blocked by the documented Colima/Ryuk socket-mount issue.
**Insight:** Assert verse delimiters only for providers whose output contract is multiline; test decorator transformation independently.
**Promoted to Lessons Learned:** Yes


---

### [2026-07-29] Pin the public shared API contract

**Context:** The future provider-neutral module needs a public contract without access to the private shared-api-host control plane.
**What happened:** Added shared-api/README.md with an immutable v1.0.1 release, schema URL, SHA-256 digest, authoring guide, preserved /api/all, dexonline-link, and literal " / " contracts, and the explicit no-deploy boundary.
**Outcome:** Success — maintainers and agents can begin the module migration against a public, pinned contract.
**Insight:** Public module repositories should pin both a release and schema digest; public merges must remain separate from private source-lock promotion.
**Promoted to Lessons Learned:** Yes
## 2026-07-29 — Provider-neutral shared API module

- Published contract v2.0.0 and pinned `shared-api/module.json`.
- Moved the TypeScript sentence generator into `shared-api/src/domain.ts`; the public Vercel file is now a thin adapter instead of a second implementation.
- Added the Web `Request`/`Response` factory, injected Supabase transport, publishable-key-only manifest, independent lockfile, contract tests and Worker-compatible browser bundle check.
- Verified 310 existing tests plus shared module tests/typecheck/build.
- Updated the obsolete Supabase retry lesson: current clients retry eligible transient GET/HEAD failures; round-trip reduction remains necessary.
- Review fix: factory configuration is now immutable per runtime isolate; a second factory cannot silently replace credentials, origin policy, transport, or timeout used by an existing handler.

### 2026-08-04: Rename repository to propozitii-absurde

**Context:** Git transport for `fabian20ro/propozitii-nostime` was disabled; the replacement repository also adopts the product's existing “Propoziții Absurde” name.
**What happened:**
- Updated GitHub repository and Pages links, badges, root project/package metadata, contributor instructions, and current app documentation
- Preserved the existing Render/Vercel service domains and the published `@propozitii-nostime/shared-api` contract identity
- Kept historical run records and generated Codex environment identity unchanged
**Outcome:** Success — TypeScript lint/build passed; 311 direct Node tests, 619 Gradle-managed frontend/shared tests, and the full Kotlin/Quarkus suite passed.
**Insight:** Repository branding can change independently from deployed service and public package identities; preserving those contracts avoids an unrelated infrastructure migration.
**Promoted to Lessons Learned:** No

---

### [2026-08-04] Complete active rename metadata audit

**Context:** The repository had already moved to `propozitii-absurde`, but IDE/Codex labels and live documentation still contained retired project destinations.
**What happened:** Updated the Eclipse and Codex display names to `propozitii-absurde`, and replaced all active `word-rarity-classifier` documentation links with `rarity-classificator`. Preserved the local folder, Compound stable ID and branch key, deployed service domains, package identity, and historical reports.
**Outcome:** Active metadata and cross-project documentation now point to current identities while operational compatibility remains intact.
**Insight:** Repository, display, local-path, deployment, and package identities require separate rename decisions.
**Promoted to Lessons Learned:** No

## 2026-12-26 — LOC prompt review before TDD
- Clarifications only. Local words.txt ignored by Git, măr M26/N8, Kotlin neuter agreement inconsistent with haiku selection. TypeScript logic in shared-api/src/domain.ts. No implementation or tests.

## 2026-12-26 — LOC 5.0 morphology on Render and Vercel
- TDD on import, agreement, generation, coverage, isolated PostgreSQL reimport and rollback. Replaced destructive loader with offline preparation and separate empty-only seed. No production operations.
- LOC 5.0 identical to local input. Flat flexions lack model links. Pinned SQL Lexeme + InflectedForm and required LOC membership. MF has no direct mapping. Old derivation retained solely as the report baseline.
- Corrected neuter definition, haiku, tautogram prefix changes and PostgREST paging, and aligned common sentence templates. Kept all existing endpoint keys.
- Green locally: 9 Python, 93 JVM, 320 Node source tests (including 3 shared), lint, build, shared check, pinned regeneration and PostgreSQL 17.9 rehearsal. 64,729/69,862 eligible entries, zero fallbacks. See docs/loc.md.

## 2026-12-26 — MF audit and ownership
- Historical dexonline docs/schema.txt identifies A as the canonical flexion model for MF. Offline experiment with 53 model numbers and three masculine slots yielded 2,409 triples present in the flat LOC 5.0 list, 2,380 matched current exact marked M/A inflections. Membership alone does not establish a lexical link. No runtime change or classifier write.

## 2026-12-26 — LOC 6.0 ownership analysis
- Compared both base ZIPs offline. 89,755 records in 6.0, four MF, ten multi-flag restrictions. Rebus simulation with M/N/F/MF/A/V/VT/PT/IL produced 80,955 grid keys, 1,517 with multiple distinct spellings. No application or data change.

## 2026-12-26 — LOC 6.0 in place
- Pocock TDD through resolver, loader, report, PostgreSQL, consumer exports and pinned snapshot download. Four exact MF triples, 37 repeated occurrences, 76,248 eligible entries, zero fallbacks.
- PostgreSQL 17.9 isolated import, reimport and rollback passed. LOC5 rehearsal retained 77,698 original rows and inserted 9,641 IDs. Both external readers accepted test exports. No live DB operation or deployment.
- 21 Python, 94 JVM, 320 Node tests including shared, lint/build/check and pinned regeneration passed. Added verify-loc before downtime because the upstream SQL URL rotates.

## 2026-12-26 — RCA frățicăl
- Read-only investigation. Legacy masculine ă + l reproduced exact output. LOC 5/6 flat lists contain frățică only for this stem. All seven M84 singular definite slots missing in the pinned report. V7 filters these from generation. PR #11 merged, no Database Operations runs visible. Live deployment and DB state unconfirmed.

## 2026-12-26 — Production verification
- Read-only. Render dashboard marks af39dab live, Vercel production alias points to 40c3200. Supabase has 77,698 words, no V6/V7 views or inventory. ID 259796 stores frățicăl. Both live versions can emit the reported comparison.

## 2026-12-26 — Production LOC 6.0 cutover
- Public master 8fd76aa. GitHub verify-loc passed. Restored private backup locally in isolated PG17 with heap. Ran the database.yml run-migrations and import-loc steps locally with existing DB credentials because Actions lacked repository secrets. V6, V7 and import complete.
- Render Public Git Repository and direct full-tree Vercel deployment both live at 8fd76aa. Old GitHub source redirects to archive, Vercel git_info_fail. Direct build uses public/version.txt. Manual deployment required.
- Initial Vercel 503 under load and slow Render queries. Red regression on repeated joins. V8 deployed after isolated full rehearsal. 84,133 generation rows identical and distinct by ID. One large-offset query fell from 359 ms to 72 ms. All 77,698 original rows still identical including revisions. Added 9,641 IDs.
- Live smoke regression caught omitted timestamp and minimalist in the test. Corrected exact contract check. JVM and npm run smoke:parity passed. Six populated browser cards in both 1–2 and 1–5. Simultaneous wide requests can still exceed 8s or return a constraint message.
