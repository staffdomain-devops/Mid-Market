# Feature Landscape: GitHub Actions AI Email Campaign Pipeline

**Domain:** Automated B2B outreach generation pipeline — HubSpot-integrated, GitHub Actions-orchestrated, Claude-powered
**Project:** Staff Domain Mid-Market Enterprise Outreach Automation
**Researched:** 2026-06-12
**Overall confidence:** HIGH (architecture is fully specified; features drawn from verified patterns)

---

## Context Note

This is a generation pipeline, not a sending pipeline. It generates and stores personalised campaign assets
(email sequences + SDR call notes) in HubSpot. A human SDR sends. This distinction governs the entire
feature set: reliability, auditability, and content quality matter far more than send-time optimisation
or deliverability infrastructure.

---

## Table Stakes

Features that, if missing, cause lost trust, lost revenue, or broken SDR workflows.
An SDR opening HubSpot and finding bad data, blank properties, or no notification of failure loses trust immediately.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **Per-contact property write-back** | SDRs expect subject + body for each email available directly in the contact record — this is the primary output | Low | 14 properties (`subject_1`–`subject_7`, `email_1`–`email_7`); HubSpot multi-line text limit is 65,536 chars per field (verified) |
| **SDR notes property** | SDRs need call prep in CRM before dialling — a single `sd_mm_sdr_notes` property is the contractual deliverable | Low | Plain text; must include quick brief, hook, call scripts |
| **Generated-date property** | SDRs and managers must know how fresh the content is; stale campaigns (>30 days) should be re-run | Low | `sd_mm_generated_date` date property; enables HubSpot list filtering on freshness |
| **HubSpot engagement note** | Rich HTML note on the contact record acts as a permanent log visible in the CRM activity timeline | Medium | Uses Engagements v1 API (POST); creates a NEW note each run, never overwrites; v1 deprecation is a future risk (see PITFALLS) |
| **Exponential backoff retry on all API calls** | HubSpot (190 req/10s burst, 1M/day enterprise), Anthropic, and Chorus all rate-limit; without retry, transient 429/5xx cause false failures | Medium | `tenacity` with `wait_random_exponential` + `Retry-After` header respect; 6 attempts, 60s ceiling; retry only 429 and 5xx, fail fast on 4xx |
| **DLQ record on failure** | Without a written failure record, failed contacts are invisible — they fall silently out of the pipeline, never actioned | Low | `failed_contacts.json` written to `$RUNNER_TEMP` before re-raise; contains `contact_id`, `contact_email`, `failed_step`, `error_message`, `timestamp`, `retry_count` |
| **Failure artifact upload** | Failed contacts must survive the run for recovery; in-memory DLQ is useless after runner terminates | Low | GitHub Actions `upload-artifact` step on `if: failure()`; `failed-contacts` artifact with 7-day retention |
| **Teams/Slack webhook notification on failure** | SDR managers and engineers need real-time failure alerts — email-only discovery is too slow for time-sensitive campaigns | Low | `if: failure()` step POSTs to `TEAMS_WEBHOOK_URL`; payload includes contact_email, failed_step, error excerpt, run log URL. Note: Office 365 Connectors retired March 2026 — use Power Automate Workflow URL, not old O365 Connector webhook |
| **Campaign output artifact** | Every generated campaign must be retrievable for QA, debugging, and compliance review | Low | `campaign_output.json` uploaded as artifact; 7-day retention per run; contains full reasoning + all email/SDR content |
| **Chorus AI silent fallback** | Chorus fetch failures (404 contact not found, 401 expired token, timeout) must not kill the pipeline — partial context is better than no output | Low | `fetch_chorus.py` catches 404/401/timeout, writes empty array, continues; pipeline proceeds with HubSpot-only context |
| **JSON schema validation on Claude output** | If Claude returns malformed JSON or missing keys, `write_hubspot.py` will silently write blank or corrupt properties | Medium | Post-process output: strip markdown fences, validate required keys (`email_1`–`email_4`, `sdr_call_notes`), raise structured error with schema diff if invalid |
| **Token substitution in prompt template** | `{{token.name}}` placeholders must be fully resolved before Claude call; unresolved tokens produce hallucinated context | Low | `generate_campaign.py` substitutes all tokens; any unresolved placeholder should raise, not silently pass empty string to Claude |
| **$RUNNER_TEMP inter-step data isolation** | Scripts must not share state via environment variables (size limits apply to large JSON); inter-step data must survive step failures for debugging | Low | All data flows via named JSON files in `$RUNNER_TEMP`; each script reads its required inputs at startup, writes its output before exit |
| **Make.com → GitHub Actions trigger** | Without the trigger layer, the pipeline requires manual dispatch — defeats the purpose of automation | Medium | `workflow_dispatch` via GitHub API; inputs: `contact_id` + `contact_email`; Make.com scenario watches HubSpot list membership |

---

## Differentiators

Features that separate a high-quality pipeline from a basic one. Not expected by default,
but each materially improves SDR outcomes or operator confidence.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Track A/B account classification** | Existing-offshore vs first-time-offshorer requires fundamentally different talk tracks; a single template produces generic output for 50% of contacts | Medium | Implemented in the prompt: offshoring signals → Track A (displace incumbent) or Track B (educate/de-risk). Classification evidence written to `reasoning` block in output JSON |
| **Buying committee mapping** | Enterprise deals are multi-stakeholder; single-threaded outreach fails; surfacing committee gaps for the SDR is high value | Medium | Prompt reads ALL associated HubSpot contacts, assigns committee roles (economic buyer, functional sponsor, gatekeeper, CHRO, CISO), outputs gap list in `sdr_call_notes.quick_brief` |
| **Per-persona email targeting** | Writing to the right persona (CFO vs COO vs CHRO) with the right angle dramatically increases reply rates at enterprise | Low | Prompt selects priority persona from committee map; email angles follow persona table (margin/TCO for CFO, scalability for COO, IR risk for CHRO, ISO 27001 for CISO) |
| **Chorus AI transcript enrichment** | Call transcript context prevents re-pitching already-covered ground and enables evidence-led follow-up | High | `fetch_chorus.py` sources conversation IDs from meeting note regex + company-name search; fetches utterances; assembles labelled transcript blocks for prompt; silent-fails gracefully |
| **12-month engagement history in context** | Cold prompt without history context produces generic output; history-aware prompts produce re-engagement-appropriate or continuity-aware campaigns | Medium | `fetch_hubspot.py` fetches email engagements + meeting engagements (v1 + v4 associations API) for past 12 months; HTML stripped from email bodies; assembled as labelled activity history |
| **Reasoning block in output JSON** | Opaque AI output is unauditable; surfacing the classification evidence, signal used, and meeting evidence check enables SDR QA | Low | Claude returns `reasoning` object containing `drop_reason_classification`, `track_classification`, `signal_used`, `meeting_evidence_check`; written to HubSpot note |
| **Runtime campaign tokens** | Time-sensitive context (EOFY timing, days to deadline, current date) changes campaign tone; static prompts miss seasonal windows | Low | `compute_campaign_tokens.py` computes `current_date`, `eofy_timing_context` (`pre_eofy_full` / `pre_eofy_compressed` / `post_eofy`), `days_to_eofy`; injected via `{{token.*}}` placeholders |
| **Anti-hallucination guardrails in system prompt** | AI email generators without explicit guardrails produce invented statistics, wrong certifications, fabricated signals; any of these reaching a prospect destroys credibility | Low | System prompt enforces: ISO 27001 only (not SOC 2/HIPAA/PCI); no fabricated signals; no unsupported savings figures; attribute all external facts; Australian English; no em dashes |
| **`sd_mm_generated_date` enables list-based re-run triggers** | Without a generation date, there is no automated way to identify stale campaigns for re-generation | Low | Date property + HubSpot list filter (`generated_date < 30 days ago`) = self-maintaining freshness queue for Make.com |
| **HTML note body with campaign brief** | Plain-text notes lose structure; a rich HTML note with the full account brief and email sequence readable in CRM is a significant SDR UX improvement | Low | `write_hubspot.py` builds HTML note: account snapshot, classification, signal, committee map, email sequence preview; posted as engagement note |
| **`max_tokens=16384` single-pass generation** | Split calls (brief first, emails second) double latency and API cost; single-pass with sufficient token budget produces the full output in one call | Medium | Uses `claude-sonnet-4-6` with `max_tokens=16384`; system prompt instructs return-only-raw-JSON; post-processor strips any markdown fences from response |
| **Post-processing: banned punctuation strip** | Em dashes in AI output break the Australian English voice requirement; automated stripping prevents manual review load | Low | `generate_campaign.py` strips em dashes (`—`, `–` when used as separators) after JSON parse; applied to all string values in output |

---

## Anti-Features

Things to deliberately NOT build in v1. Each has a clear reason and an alternative.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| **Email sending** | This pipeline generates assets for SDR-sent outreach; automated sending removes human review, risks deliverability damage, and violates the account-based strategy (SDR must thread the committee) | Store in HubSpot properties; SDR sends manually from CRM or sequence tool |
| **Reply handling / inbox parsing** | Inbound automation requires intent classification, conversation state tracking, and escalation logic — an entirely separate system with high failure modes | Out of scope v1; replies go to SDR's inbox for human response |
| **Multi-language / non-Australian-English output** | Adds prompt complexity, testing overhead, and risks mixing language contexts in a pipeline that has hard-coded AU context triggers (CPS 230, Fair Work, Privacy Act) | English/Australian English only; internationalisation is a v2 decision after validation |
| **Real-time streaming output** | GitHub Actions is a batch runner; streaming Claude output adds architectural complexity (chunked writes, partial state) with no user-facing benefit in an async pipeline | Batch call; write complete output after generation completes |
| **CRM write-back beyond HubSpot** | Zoho, Salesforce, and other CRMs each require separate SDK integration, property mapping, and schema validation; scope creep risk is high | HubSpot only; other CRMs are a v2 migration decision |
| **Make.com scenario as code** | Make.com config is visual/declarative; code-managing it adds a brittle JSON export/import cycle with no CI enforcement | Document the scenario in prose; treat Make.com as infrastructure, not application code |
| **A/B variant generation** | Generating multiple email variants per contact doubles Claude token cost and adds SDR decision overhead without validated lift data | Single sequence per run; re-run the pipeline with a different context or signal to produce a new variant if needed |
| **Deliverability infrastructure (warm-up, domain health)** | This pipeline stores generated content in HubSpot; it does not send email; deliverability is the concern of the sending tool (HubSpot Sequences, Salesloft, etc.) | Out of scope; document that sending infrastructure is the SDR team's responsibility |
| **Contact deduplication / merge logic** | HubSpot contact deduplication is a CRM hygiene problem; the pipeline should trust its `contact_id` input and not attempt CRM repair | If a duplicate contact is triggered, the pipeline generates a campaign for that contact_id; deduplication is a pre-trigger concern handled in Make.com or HubSpot |
| **Approval workflow / human-in-the-loop before write** | An approval gate before HubSpot write adds a blocking async step that stalls the pipeline; SDR review is naturally deferred — they review in HubSpot before sending | Write to HubSpot immediately; SDR reviews in CRM before using; `reasoning` block enables QA without blocking generation |
| **OpenTelemetry / external observability platform** | DataDog/Sentry/OTel integration adds infrastructure overhead; GitHub Actions native logs + artifact storage + Teams notifications are sufficient for a single-contact-per-run pipeline | Use GitHub Actions run logs + artifacts + Teams webhook; escalate to external observability only if run volume exceeds 200+/day |

---

## Feature Dependencies

```
Make.com trigger
  └── workflow_dispatch input (contact_id, contact_email)
        └── fetch_hubspot.py
              ├── contact properties
              ├── 12-month email + meeting history
              ├── associated contacts (committee mapping)
              └── Chorus conversation IDs (regex extraction)
                    └── fetch_chorus.py
                          └── call transcripts (silent-fail safe)
        └── compute_campaign_tokens.py
              └── runtime tokens (current_date, eofy_timing_context, days_to_eofy)
        └── generate_campaign.py
              ├── reads: hubspot_contact.json + chorus_transcripts.json + campaign_tokens.json
              ├── token substitution in prompt_template.md
              ├── Claude API call (single-pass, max_tokens=16384)
              ├── JSON schema validation (required keys check)
              ├── post-processing (em dash strip)
              └── writes: campaign_output.json
                    └── write_hubspot.py
                          ├── 14 contact properties (subject_1–7, email_1–7)
                          ├── sd_mm_sdr_notes property
                          ├── sd_mm_generated_date property
                          └── HTML engagement note (new, not overwrite)

On any step failure:
  └── write_dlq() → failed_contacts.json in $RUNNER_TEMP
        ├── upload-artifact: failed-contacts
        └── POST Teams webhook (contact_email, failed_step, error excerpt, run URL)

On success:
  └── upload-artifact: campaign-output (campaign_output.json, 7-day retention)
```

Critical dependency chains:
- `fetch_hubspot.py` must succeed before any downstream step — it is the only non-fallback-able step
- `fetch_chorus.py` can produce empty output without blocking — downstream consumes empty array safely
- `compute_campaign_tokens.py` must produce `current_date` at minimum — prompt will fail token substitution otherwise
- JSON schema validation in `generate_campaign.py` must gate `write_hubspot.py` — partial writes produce corrupt CRM state

---

## MVP Recommendation

The project is greenfield with a well-specified architecture. All table stakes features should ship in the
initial build — they are interdependent (missing one breaks the chain) and each is low-to-medium complexity.

**Build in v1 (table stakes, all required):**
1. All five Python scripts in the architecture sequence
2. DLQ write + failure artifact upload + Teams webhook notification
3. JSON schema validation on Claude output
4. HubSpot property write-back (14 properties + SDR notes + generated date)
5. HubSpot engagement note creation
6. Campaign output artifact upload

**Build in v1 (differentiators with high ROI relative to complexity):**
1. Track A/B classification (low complexity, high campaign quality impact)
2. Buying committee mapping (in prompt — no extra code; high SDR value)
3. Anti-hallucination guardrails in system prompt (already specified)
4. Reasoning block in output (already in schema; no extra work)
5. Runtime campaign tokens / EOFY timing context (specified; low complexity)
6. Post-processing em dash strip (low complexity; required for voice consistency)

**Defer to v2 (differentiators requiring validated need):**
- Chorus AI company-name search fallback (additional Chorus API endpoint; validate if regex-only coverage is sufficient first)
- `sd_mm_generated_date` HubSpot list filter + auto-re-run trigger in Make.com (requires validated campaign lifetime data)
- HTML note body richness improvements (iterate based on SDR feedback)

---

## Sources

- HubSpot property field type limits (multi-line text 65,536 chars): https://knowledge.hubspot.com/properties/property-field-types-in-hubspot
- HubSpot API rate limits (enterprise: 190/10s burst, 1M/day): https://developers.hubspot.com/docs/guides/apps/api-usage/usage-details
- HubSpot Engagements v1 API (note creation, deprecation risk flagged): https://www.scopiousdigital.com/blog/hubspot-api-rate-limits-production
- Tenacity retry pattern (exponential backoff, Retry-After header): https://tenacity.readthedocs.io/
- DLQ patterns (failure isolation, metadata enrichment, classification): https://codelit.io/blog/dead-letter-queue-patterns
- GitHub Actions Teams notification (Power Automate Workflow URL, O365 Connectors retired March 2026): https://techresolve.blog/2025/12/16/alerting-on-github-actions-workflow-failures-via-m/
- GitHub Actions artifact retention (default 90 days, configurable): https://oneuptime.com/blog/post/2026-01-25-github-actions-artifacts/view
- Idempotency in data pipelines (upsert/overwrite pattern): https://airbyte.com/data-engineering-resources/idempotency-in-data-pipelines
- B2B AI outreach personalisation patterns: https://pipeline.zoominfo.com/sales/ai-outreach-tools
- Enterprise outreach automation anti-patterns (spam risk, compliance): https://www.joinvalley.co/blog/how-to-automate-b2b-outreach-with-ai
- Chorus AI integration and pipeline patterns: https://www.zoominfo.com/products/chorus
