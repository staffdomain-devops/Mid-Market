# Project Research Summary

**Project:** Staff Domain Mid-Market Enterprise Outreach Automation
**Domain:** GitHub Actions AI outreach generation pipeline (HubSpot + Chorus AI + Claude)
**Researched:** 2026-06-12
**Confidence:** HIGH

---

## Executive Summary

This is a generation pipeline, not a sending pipeline. The system listens for HubSpot list membership changes via Make.com, triggers a GitHub Actions `workflow_dispatch` per contact, and runs a strictly sequential five-script pipeline: fetch CRM context, fetch call transcripts, compute timing tokens, generate campaign content with Claude, and write results back to HubSpot. A human SDR reviews the output in HubSpot and sends manually. This architectural constraint governs every feature and scoping decision: reliability, auditability, and content quality are the only levers that matter. There is no useful partial state -- a missing link in the chain produces nothing an SDR can act on.

The recommended build approach is a single-job, sequential-step GitHub Actions workflow using `$RUNNER_TEMP` JSON files for inter-step data isolation. Every script is independently testable, every step is independently observable in the Actions log, and failure handling (DLQ + artifact + Teams notification) is implemented as conditional tail steps on the same job. All table stakes features build together in a single phase because they are an indivisible dependency chain. All differentiators with low incremental complexity (Track A/B classification, buying committee mapping, anti-hallucination guardrails, reasoning block, runtime EOFY tokens) are already embedded in the prompt design and should ship in v1.

The research identified six production-critical implementation patterns that differ from the `rebuild-prompt.md` baseline and must be applied during the initial build, not retrofitted: (1) `max_retries=0` on the Anthropic SDK client to prevent double-retry hangs of 10-18 minutes; (2) Structured Outputs API (`output_config` with `json_schema`) on the Claude call -- now GA on `claude-sonnet-4-6` -- eliminates JSON fence parsing entirely; (3) HubSpot `Retry-After` header is in milliseconds not seconds -- a naive implementation stalls for 2+ hours on a single 429; (4) use the HubSpot v3 notes API (`POST /crm/v3/objects/notes`) not the v1 engagements endpoint which is on a documented sunset track; (5) check `stop_reason == "max_tokens"` before `json.loads()` because truncation and fence-wrapping produce identical `JSONDecodeError` symptoms; (6) write a DLQ sentinel at script startup so crash-at-import failures are still captured before any exception handling runs.

---

## Key Findings

### Recommended Stack

The stack in `PROJECT.md` has three stale version references that must be corrected. The `rebuild-prompt.md` baseline lists `anthropic>=0.30.0` -- the current version is `0.109.1` (released 2026-06-09). `actions/setup-python` should be `v6` (node24 runtime, released 2026-01-22). The `actions/upload-artifact` v1/v2/v3 artifact service was permanently retired 2025-02-01 -- v4 is mandatory with `run_id`-suffixed names for immutability. All other dependencies (`hubspot-api-client>=12.0.0`, `tenacity>=9.1.4`, `requests>=2.32.0`, `tiktoken>=0.13.0`, `beautifulsoup4>=4.14.x`) are at correct versions or need minor correction (`requests>=2.32.0` patches CVE-2024-35195; `PROJECT.md` lists `2.31.0`).

The key architectural constraint on the stack is `max_retries=0` on the Anthropic client. The SDK defaults to `max_retries=2`. With tenacity also wrapping, worst-case stacking produces 18+ minutes of silent hanging per failed request before job timeout. Tenacity is the sole retry controller across all three API clients. The shared `_is_retryable()` predicate must handle both `ApiException` (HubSpot SDK, uses `.status` attribute) and `requests.HTTPError` (uses `.response.status_code`) separately -- they have different attribute paths and a single predicate covering only one type will silently fail to retry the other.

**Core technologies:**
- Python 3.12 on `ubuntu-latest` -- constrained by PROJECT.md; pre-installed on Ubuntu 24.04 LTS; supported by all dependencies
- `anthropic==0.109.1` -- current; pin `<1` to prevent v1 breaking changes; `max_retries=0` mandatory
- `hubspot-api-client==12.0.0` -- v12 stable (released 2025-05-07); use `access_token=` init (hapikey removed in v5.1.0)
- `tenacity==9.1.4` -- sole retry authority across all three API clients; composable `wait` strategies via `|` operator
- `requests==2.32.3` -- Chorus AI calls, HubSpot v3 notes write, Teams webhook; patches CVE-2024-35195
- `tiktoken==0.13.0` -- local token counting before Claude call; use `cl100k_base` encoding (not `gpt2`)
- `beautifulsoup4==4.14.x` -- HTML stripping from HubSpot email engagement bodies; `html.parser` stdlib backend
- `actions/upload-artifact@v4` -- mandatory; v1/v2/v3 retired 2025-02-01; artifact names must include `run_id` for uniqueness
- `actions/setup-python@v6` -- current (node24 runtime); use `cache-dependency-path` pointing to `Mid Market/requirements.txt`

### Expected Features

The pipeline is a linear dependency chain. Any missing table stakes feature breaks the whole pipeline -- there is no useful partial output state for an SDR. All table stakes features build together in Phase 1.

**Must have (table stakes):**
- HubSpot property write-back (14 properties: `subject_1`--`subject_7`, `email_1`--`email_7`) -- primary SDR deliverable
- `sd_mm_sdr_notes` property -- call prep written to CRM before SDR dials
- `sd_mm_generated_date` property -- enables HubSpot list filtering on freshness for automated re-run triggers
- HubSpot engagement note (rich HTML, v3 notes API) -- permanent timeline log in CRM activity view
- Exponential backoff retry on all API calls (tenacity, 6 attempts, 300s ceiling, `Retry-After` respect with ms-to-s conversion)
- DLQ record on failure -- `failed_contacts.json` with `contact_id`, `email`, `failed_step`, `error`, `timestamp`; sentinel written at script startup before any exception handling
- Failure artifact upload -- `if: failure()`, `if-no-files-found: ignore`, 30-day retention
- Teams webhook notification on failure -- Power Automate Workflow URL (O365 Connectors retired March 31 2026; old connector URLs are dead)
- Campaign output artifact -- `if: always()`, 7-day retention, `run_id`-suffixed name
- Chorus AI silent fallback -- 404/401/timeout produces empty array; pipeline continues with HubSpot-only context; startup token validation to surface misconfigured `CHORUS_API_TOKEN` explicitly
- Structured Outputs API on Claude call -- guarantees raw JSON, eliminates fence parsing; `stop_reason` check before `json.loads()`; schema validation before HubSpot write
- Token substitution in prompt template -- unresolved `{{token.*}}` placeholders must raise, not silently pass empty string to Claude
- `$RUNNER_TEMP` inter-step data isolation -- all JSON via named files; no `GITHUB_ENV` for structured data (48KB limit)
- Make.com `workflow_dispatch` trigger -- `contact_id` + `contact_email` inputs; explicit bash validation step (`required: true` in workflow YAML does not prevent Make.com from sending empty strings via the API)

**Should have (differentiators, low incremental cost, include in v1):**
- Track A/B account classification -- existing-offshore vs first-time-offshorer; fundamentally different talk tracks; implemented in prompt at no extra code cost
- Buying committee mapping -- reads all associated HubSpot contacts; outputs role gaps in SDR notes; implemented in prompt
- Per-persona email targeting -- CFO/COO/CHRO/CISO angles from committee map; implemented in prompt
- Anti-hallucination guardrails -- ISO 27001 only, no fabricated signals, Australian English, no em dashes; implemented in system prompt
- Reasoning block in output JSON -- `drop_reason_classification`, `track_classification`, `signal_used`, `meeting_evidence_check`; already in schema
- Runtime EOFY timing tokens -- `current_date`, `eofy_timing_context` (`pre_eofy_full` / `pre_eofy_compressed` / `post_eofy`), `days_to_eofy`; low complexity
- Post-processing em dash strip -- applied after JSON parse to all string values; approximately 3 lines of code
- 12-month engagement history in context -- `fetch_hubspot.py` fetches email + meeting engagements; HTML stripped via bs4

**Defer to v2:**
- Chorus AI company-name search fallback (validate regex-only conversation ID coverage is sufficient first)
- Automated re-run trigger in Make.com based on `sd_mm_generated_date` list filter (needs validated campaign lifetime data)
- HTML note body richness improvements (iterate based on SDR feedback)

**Anti-features (do not build in v1):**
- Email sending -- this pipeline generates; SDRs send manually
- Reply handling / inbox parsing -- separate system, out of scope
- A/B variant generation -- doubles Claude cost without validated lift data
- Real-time streaming -- GitHub Actions is batch; no user-facing benefit
- Approval gate before HubSpot write -- blocks pipeline; SDR reviews in CRM before sending

### Architecture Approach

The pipeline is a single-job, sequential-step GitHub Actions workflow. Data flows in one direction only: fetch scripts write to `$RUNNER_TEMP` JSON files, the generate script reads all three upstream files and writes `campaign_output.json`, the write script reads campaign output and pushes to HubSpot. No script calls another script directly -- the YAML workflow is the sole orchestrator. This makes each script independently testable (export `RUNNER_TEMP=/tmp` locally) and provides step-level granularity in the Actions log. Failure handling is two conditional tail steps: artifact upload and Teams notification, both gated on `if: failure()`.

The critical build order is strictly sequential and dependency-driven: workflow skeleton + input validation first, then `fetch_hubspot.py` (the only non-fallback-able step), then `fetch_chorus.py` (depends on HubSpot output for conversation IDs), then `compute_campaign_tokens.py` (independent but must precede generate), then `generate_campaign.py` (reads all three upstream files -- highest-risk step), then `write_hubspot.py`, then failure handling tail steps. HubSpot custom properties and Private App scopes must be configured as Phase 0 prerequisites, not Phase 1 code deliverables.

**Major components:**
1. `campaign.yml` -- orchestration; step sequencing, per-step secrets injection (`env:` only, not `GITHUB_ENV`), bash input validation step, concurrency group keyed on `contact_id`
2. `fetch_hubspot.py` -- CRM data retrieval; contact properties, 12-month email/meeting history, associated contacts, Chorus conversation ID regex extraction; writes `hubspot_contact.json`
3. `fetch_chorus.py` -- transcript retrieval with startup token validation, explicit 401 logging, silent fallback on 404/401/timeout; writes `chorus_transcripts.json`
4. `compute_campaign_tokens.py` -- runtime token calculation (`current_date`, `eofy_timing_context`, `days_to_eofy`); writes `campaign_tokens.json`
5. `generate_campaign.py` -- highest-risk step; prompt assembly, token substitution, Structured Outputs Claude call, `stop_reason` check, schema validation, em dash strip, DLQ sentinel write at startup; writes `campaign_output.json`
6. `write_hubspot.py` -- CRM write-back; 14 contact properties with `safe_truncate()` (65,000 char limit), SDR notes, generated date, HTML note via v3 notes API with contact association `typeId: 202`
7. `prompt_template.md` -- static AI instruction with `{{token.*}}` placeholders; consumed by `generate_campaign.py`
8. `scripts/utils.py` -- shared `_is_retryable()` (separate `ApiException` and `HTTPError` paths), `RetryAfterWait` (with ms conversion, 30s cap), `write_dlq()`, `safe_truncate()`; prevents duplication across four scripts

### Critical Pitfalls

1. **Anthropic SDK double-retry (silent 10-18 minute hangs)** -- SDK defaults to `max_retries=2`. With tenacity also wrapping, a single 504 produces up to 12 API calls and 18+ minutes of silent hanging before job timeout. DLQ never writes because the job times out rather than failing cleanly. Fix: `anthropic.Anthropic(api_key=..., max_retries=0)` on first line of `generate_campaign.py`. Non-negotiable.

2. **Claude JSON fence wrapping -- now fully preventable via Structured Outputs** -- Claude probabilistically wraps JSON output in triple-backtick fences even when instructed not to. The Structured Outputs API (`output_config` with `json_schema`) is GA on `claude-sonnet-4-6` as of November 2025, requires no beta header, and guarantees raw JSON with no fences and no preamble. Use it. The defensive fence-stripping regex is a fallback only if `output_config` cannot be used for a specific call.

3. **HubSpot `Retry-After` in milliseconds, not seconds** -- HubSpot returns values like `"10000"` meaning 10 seconds. A naive `float(retry_after)` interprets this as 10,000 seconds (2.7 hours), stalling the job against the 6-hour Actions timeout. Fix: divide by 1000 if the value exceeds 60; cap at 30s as an absolute ceiling.

4. **HubSpot v1 engagements endpoint on sunset track** -- `POST /engagements/v1/engagements` is the documented legacy endpoint. Use `POST /crm/v3/objects/notes` with `hs_note_body` (HTML accepted) and contact association `typeId: 202`. Requires `crm.objects.notes.write` scope. Build against v3 from day one -- do not migrate later.

5. **`stop_reason: "max_tokens"` truncation looks identical to fence-wrapping failures** -- If Claude truncates mid-JSON, `json.loads()` throws `JSONDecodeError` -- the same exception as fence-wrapping. Without checking `response.stop_reason` first, truncation is misdiagnosed as a prompt formatting issue. Fix: check `stop_reason == "max_tokens"` before any JSON parsing and raise a distinct error with the output token count.

6. **DLQ sentinel write at script startup** -- If a script crashes at import or before `write_dlq()` is called, no DLQ file is written. The failure artifact upload step finds nothing, exits 0 with a warning, and the Teams notification fires with no structured error detail. Fix: write a minimal sentinel DLQ entry at the top of `main()` in every script; overwrite with actual error on exception.

---

## Implications for Roadmap

This project has no ambiguous phase boundaries. The architecture research defines a strict build order, and the feature research confirms all table stakes features are an indivisible chain. Three phases: pre-build setup, the complete pipeline build, and post-launch validation.

### Phase 0: Pre-Build Setup
**Rationale:** Three infrastructure prerequisites block any code from running against real data. None are code deliverables -- they are portal configuration tasks requiring access to HubSpot, GitHub, and Make.com. They must be completed before Phase 1 testing can begin.
**Delivers:** Live environment ready to receive the pipeline
**Tasks:**
- Create HubSpot Private App with minimum required scopes: `crm.objects.contacts.read`, `crm.objects.contacts.write`, `crm.objects.owners.read`, `crm.objects.emails.read`, `crm.objects.meetings.read`, `crm.objects.notes.read`, `crm.objects.notes.write`
- Create all HubSpot custom contact properties: `subject_1`--`subject_7`, `email_1`--`email_7` (multi-line text), `sd_mm_sdr_notes` (multi-line text), `sd_mm_generated_date` (date)
- Add all four GitHub Actions secrets: `HUBSPOT_API_KEY`, `ANTHROPIC_API_KEY`, `CHORUS_API_TOKEN`, `TEAMS_WEBHOOK_URL` (Power Automate Workflow URL -- not O365 Connector)
- Configure Make.com scenario to watch HubSpot list and fire `workflow_dispatch` with `contact_id` + `contact_email`
**Avoids:** Scope confusion between portal configuration and code deliverables
**Research flag:** Standard -- well-documented portal configuration; no deep research needed

### Phase 1: Core Pipeline Build
**Rationale:** All table stakes features form an indivisible dependency chain. The first meaningful output is a complete campaign written to HubSpot. Build the full pipeline end-to-end as a single phase, following the strict build order defined in ARCHITECTURE.md. The six critical pitfall patterns are non-negotiable implementation requirements to apply during build, not post-build hardening.
**Delivers:** Fully functional end-to-end pipeline; first real campaign generated and written to HubSpot
**Scripts to build (in dependency order):**
- `requirements.txt` with corrected pinned versions (`anthropic==0.109.1`, `requests==2.32.3`, others as in STACK.md)
- `scripts/utils.py` -- shared `_is_retryable()` (separate `ApiException` and `HTTPError` paths), `RetryAfterWait` (ms conversion, 30s cap), `write_dlq()`, `safe_truncate()`
- `campaign.yml` -- workflow skeleton, bash input validation step (env-var injection pattern, not direct interpolation), concurrency group, per-step secrets injection
- `fetch_hubspot.py` -- contacts v3, 12-month email/meeting history, associated contacts, Chorus conversation ID regex extraction
- `fetch_chorus.py` -- startup token validation, per-transcript fetch, explicit 401 logging, silent fallback
- `compute_campaign_tokens.py` -- `current_date`, `eofy_timing_context`, `days_to_eofy`
- `prompt_template.md` -- Staff Domain enterprise engagement prompt with `{{token.*}}` placeholders
- `generate_campaign.py` -- Structured Outputs API call, `stop_reason` check, schema validation, em dash strip, DLQ sentinel at startup
- `write_hubspot.py` -- 14 contact properties with `safe_truncate()`, SDR notes, generated date, v3 notes HTML note
- Failure tail steps in `campaign.yml` -- DLQ artifact (`if: failure()`, `if-no-files-found: ignore`, 30-day retention), Teams webhook (`if: failure()`), campaign output artifact (`if: always()`, 7-day retention)
**Critical patterns (apply during build, not after):**
- `max_retries=0` on Anthropic client
- `output_config` Structured Outputs on Claude call
- `Retry-After` ms-to-s conversion in `RetryAfterWait`
- `stop_reason == "max_tokens"` check before `json.loads()`
- DLQ sentinel write at top of every script `main()`
- HubSpot v3 notes API (not v1 engagements)
**Research flag:** No additional research needed -- all patterns fully specified in STACK.md, ARCHITECTURE.md, PITFALLS.md. Build directly.

### Phase 2: SDR Validation and Hardening
**Rationale:** After first real campaigns are generated and written to HubSpot, the SDR team reviews output quality before the pipeline runs at volume. Phase 2 closes the feedback loop and addresses prompt tuning discovered from real runs.
**Delivers:** Pipeline approved for production volume; SDR team confident in output quality
**Tasks:**
- Run pipeline against 5-10 real contacts; collect SDR feedback on email quality and SDR notes usefulness
- Tune `prompt_template.md` based on feedback (Track A/B classification accuracy, committee mapping gaps, email tone)
- Validate Chorus AI integration coverage (regex-only conversation ID extraction sufficient, or is company-name search fallback needed?)
- Validate Teams webhook payload format readable by SDR manager
- Confirm `sd_mm_generated_date` list filter logic for future Make.com re-run automation
**Research flag:** Empirical validation -- no research sprint needed. Chorus company-name search endpoint needs a targeted spike if regex-only coverage is insufficient.

### Phase 3 (v2, Defer): Operational Enhancements
**Rationale:** Build only after Phase 2 confirms the pipeline delivers value and volume justifies complexity.
**Candidates:** Chorus company-name search fallback; automated re-run trigger via `sd_mm_generated_date` list filter; HTML note body richness improvements; batch backfill workflow (separate YAML dispatching individual `workflow_dispatch` runs).
**Research flag:** Each candidate needs a targeted spike before scoping.

### Phase Ordering Rationale

- Phase 0 must precede Phase 1: HubSpot properties not existing causes `write_hubspot.py` to return 400 on every run; missing Private App scopes return 403s silently on specific operations that are easily misdiagnosed as code bugs.
- Phase 1 is a single indivisible phase: the feature dependency chain has no useful intermediate stopping point; a partial build delivers nothing to an SDR.
- The six critical pitfall patterns must be implemented during Phase 1, not retrofitted. Retrofitting `max_retries=0` after the first production hang wastes a billable run. Retrofitting the v3 notes API after v1 is sunset forces an emergency migration.
- Phase 2 cannot be planned in detail before Phase 1 completes -- prompt quality and Chorus coverage are empirically determined from real runs.

### Research Flags

Standard patterns (build directly, skip research phase):
- **Phase 0:** Portal configuration; fully documented in HubSpot, GitHub, and Make.com official docs
- **Phase 1:** All implementation patterns fully specified in STACK.md, ARCHITECTURE.md, PITFALLS.md; no unknowns remain

Needs targeted spike before planning:
- **Chorus company-name search fallback (Phase 3 candidate):** API endpoint not fully documented; needs investigation before scoping
- **Make.com re-run list filter logic (Phase 3 candidate):** Watch module behaviour with date-filtered HubSpot lists needs validation against real list membership change events

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All versions verified against PyPI and official changelogs as of 2026-06-12. Three stale versions in PROJECT.md identified and corrected. |
| Features | HIGH | Architecture fully specified; feature boundaries unambiguous. Generation-not-sending distinction is clear. O365 Connector retirement confirmed with replacement pattern. |
| Architecture | HIGH | Patterns verified against official GitHub Actions documentation. RUNNER_TEMP behaviour, GITHUB_OUTPUT size limits, and secrets scoping all from official sources. |
| Pitfalls | HIGH | All six critical pitfalls confirmed via official docs or real-world bug reports with linked issue numbers. HubSpot Retry-After milliseconds behaviour confirmed. Structured Outputs GA confirmed. |

**Overall confidence:** HIGH

### Gaps to Address

- **HubSpot v1 engagements exact sunset date:** No announced date as of 2026-06-12 -- endpoint still responds. Recommendation to use v3 notes from day one stands regardless. Monitor HubSpot changelog.
- **Chorus company-name search endpoint:** Deferred to Phase 3. Needs targeted Chorus API research spike if Phase 2 shows regex-only coverage is insufficient.
- **`requests` version correction:** `PROJECT.md` lists `requests>=2.31.0`; correct to `requests==2.32.3` in `requirements.txt` (patches CVE-2024-35195).
- **Make.com PAT scope validation:** Fine-grained PAT needs `actions:write` scope (or `repo` for classic tokens). Confirm during Phase 0 setup before first test run.

---

## Sources

### Primary (HIGH confidence)
- PyPI release pages -- anthropic v0.109.1, hubspot-api-client v12.0.0, tenacity v9.1.4, tiktoken v0.13.0, requests v2.32.3, beautifulsoup4 v4.14.x
- Anthropic platform docs -- Structured Outputs (GA on claude-sonnet-4-6 November 2025), prompt caching, models overview (64K output limit)
- HubSpot developer docs -- rate limits (190 calls/10s burst), property field types (65,536 char limit), deprecated APIs, v3 notes API, Private App scopes
- GitHub Actions official docs -- workflow syntax, GITHUB_OUTPUT size cap (~1 MB), RUNNER_TEMP behaviour, artifact actions (v3 retired 2025-02-01, v4 current), workflow_dispatch 25-input limit
- actions/setup-python v6 release -- node24 runtime, 2026-01-22

### Secondary (MEDIUM confidence)
- HubSpot community threads -- Retry-After header milliseconds behaviour
- GitHub community discussion #48373 -- input validation via env-var pattern
- Microsoft Tech Resolve blog (2025-12-16) -- O365 Connectors retirement March 2026, Power Automate Workflow URL replacement

### Tertiary (LOW confidence)
- NousResearch/hermes-agent issue #26293, HKUDS/nanobot issue #2511 -- Anthropic SDK double-retry in real-world bug reports
- Crawl4ai issue #1663 -- Claude JSON fence-wrapping in real-world bug report

---

*Research completed: 2026-06-12*
*Ready for roadmap: yes*