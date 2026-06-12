# Requirements — Staff Domain Mid-Market Enterprise Outreach Automation

## v1 Requirements

### SETUP — Pre-Build Configuration

- [ ] **SETUP-01**: GitHub repository `staffdomain-devops/Mid-Market` contains the project subfolder `Mid-Market/` as the working directory for the GitHub Actions workflow
- [ ] **SETUP-02**: GitHub Actions secrets configured: `HUBSPOT_API_KEY` (Private App token), `CHORUS_API_TOKEN` (format: `Token XXXXXXXX`), `ANTHROPIC_API_KEY`, `TEAMS_WEBHOOK_URL` (Power Automate Workflow URL — not O365 Connector)
- [ ] **SETUP-03**: HubSpot Private App created with scopes: `crm.objects.contacts.read`, `crm.objects.contacts.write`, `crm.objects.notes.read`, `crm.objects.notes.write`, `crm.objects.deals.read`, `crm.owners.read`, `crm.objects.companies.read`
- [ ] **SETUP-04**: HubSpot custom contact properties created: `subject_1`–`subject_7` (Single-line text), `email_1`–`email_7` (Multi-line text), `sd_mm_sdr_notes` (Multi-line text), `sd_mm_generated_date` (Date)

### TRIGGER — Make.com Integration

- [ ] **TRIGGER-01**: Make.com scenario watches a designated HubSpot list for new contacts and fires a GitHub Actions `workflow_dispatch` event via `POST https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches` with inputs `contact_id` (HubSpot numeric ID) and `contact_email`
- [ ] **TRIGGER-02**: GitHub Actions workflow validates that both `contact_id` and `contact_email` inputs are non-empty before running any scripts; fails fast with a clear error if either is missing

### PIPELINE — GitHub Actions Workflow

- [ ] **PIPE-01**: `.github/workflows/campaign.yml` runs on `ubuntu-latest`, uses `actions/checkout@v4`, `actions/setup-python@v6`, with `working-directory: Mid-Market/` and `cache: 'pip'` with `cache-dependency-path: Mid-Market/requirements.txt`
- [ ] **PIPE-02**: Workflow steps pass data between scripts via JSON files in `$RUNNER_TEMP` (`hubspot_contact.json`, `chorus_transcripts.json`, `campaign_tokens.json`, `campaign_output.json`); each step injects only the API secrets it needs via `env:`
- [ ] **PIPE-03**: `campaign_output.json` uploaded as a GitHub Actions artifact (`actions/upload-artifact@v4`, 7-day retention, `if: always()`)
- [ ] **PIPE-04**: On any step failure: `failed_contacts.json` copied from `$RUNNER_TEMP` and uploaded as `failed-contacts` artifact (`if: failure()`, `if-no-files-found: ignore`)
- [ ] **PIPE-05**: On any step failure: POST notification to `TEAMS_WEBHOOK_URL` (Power Automate Workflow URL format) with `contact_email`, `failed_step`, error excerpt, and GitHub Actions run URL

### SCRIPTS — Data Fetching

- [ ] **FETCH-01**: `scripts/fetch_hubspot.py` fetches contact properties (firstname, lastname, email, jobtitle, company, industry, num_employees, city, country, website, hubspot_owner_id), email engagements (past 12 months, HTML stripped), meeting engagements (past 12 months including notes, internal notes, attendees), CRM meeting objects via v4 associations API, deal stage, and owner first names
- [ ] **FETCH-02**: `scripts/fetch_hubspot.py` extracts Chorus conversation IDs from meeting notes via regex on `chorus.ai/meeting/XXXXXXXX`; writes `$RUNNER_TEMP/hubspot_contact.json`
- [ ] **FETCH-03**: `scripts/fetch_chorus.py` fetches call transcripts from Chorus AI (`GET https://chorus.ai/api/v1/conversations/{id}?fields=recording.utterances`); sources conversation IDs from HubSpot meeting notes regex and `INPUT_CHORUS_IDS` env var override; silent fallback (returns empty array) on 404/401/timeout; writes `$RUNNER_TEMP/chorus_transcripts.json`

### SCRIPTS — Campaign Token Computation

- [ ] **TOKEN-01**: `scripts/compute_campaign_tokens.py` computes `current_date` (ISO 8601), `campaign_timing_context` (a context label for the current campaign period), and `days_to_deadline` (integer); writes `$RUNNER_TEMP/campaign_tokens.json`

### SCRIPTS — AI Generation

- [ ] **GEN-01**: `scripts/generate_campaign.py` reads all three upstream JSON files from `$RUNNER_TEMP`, assembles `activity_history` string (labelled blocks: emails, meeting notes, call transcripts), substitutes `{{token.name}}` placeholders in `prompt_template.md`
- [ ] **GEN-02**: `scripts/generate_campaign.py` calls `claude-sonnet-4-6` with `max_tokens=16384`; Anthropic client initialized with `max_retries=0` (tenacity handles retries exclusively); uses Structured Outputs API (`output_config` with `json_schema`) to guarantee valid JSON output without fence parsing
- [ ] **GEN-03**: `scripts/generate_campaign.py` checks `stop_reason` before parsing — if `"max_tokens"`, logs truncation error and raises to trigger DLQ; post-processes output to strip banned punctuation (em/en dashes as separators); writes `$RUNNER_TEMP/campaign_output.json`
- [ ] **GEN-04**: `prompt_template.md` contains the Staff Domain Enterprise Account Engagement Prompt (from `staff_domain_enterprise_single_prompt.md`) adapted for `{{token.*}}` substitution; JSON output schema defines `email_1`–`email_4` (each with `subject` and `body`), `sdr_call_notes` (with `quick_brief`, `the_hook`, per-call objects), and `reasoning` block

### SCRIPTS — HubSpot Write-Back

- [ ] **WRITE-01**: `scripts/write_hubspot.py` writes generated content as HubSpot contact properties: `subject_1`–`subject_4` (subject lines), `email_1`–`email_4` (email bodies, up to 65,535 chars each), `sd_mm_sdr_notes` (SDR call notes as plain text), `sd_mm_generated_date` (today's date); all properties overwrite on each run
- [ ] **WRITE-02**: `scripts/write_hubspot.py` creates a new HubSpot note on the contact using the v3 Notes API (`POST /crm/v3/objects/notes`) with HTML body containing campaign brief + SDR call notes, associated to the contact via association typeId 202; note creation failure is non-fatal (logs warning, continues)

### SCRIPTS — Shared Utilities and Error Handling

- [ ] **ERR-01**: `scripts/utils.py` provides shared `_is_retryable(exc)` predicate (handles HubSpot `ApiException` on `.status`, `requests.HTTPError` on `.response.status_code`, Anthropic `RateLimitError`/`APIStatusError` on `.status_code`); retries on 429 and 5xx only
- [ ] **ERR-02**: `scripts/utils.py` provides `write_dlq(contact_id, contact_email, failed_step, error_message, retry_count)` that writes a sentinel record to `$RUNNER_TEMP/failed_contacts.json`; each script calls this at startup with `retry_count=0` to ensure the file always exists before main logic runs
- [ ] **ERR-03**: All scripts apply tenacity retry with `wait_random_exponential(multiplier=1, min=1, max=60)` combined with `RetryAfterWait` (converts `Retry-After` header from **milliseconds** to seconds); `stop_after_attempt(6) | stop_after_delay(60)`; `reraise=True`

### PROMPT TEMPLATE

- [ ] **PROMPT-01**: `prompt_template.md` uses `{{token.name}}` substitution with tokens from three namespaces: `contact.*` (all HubSpot contact properties), `crm.full_activity_history` (assembled email + meeting + transcript string), `campaign.*` (runtime tokens from compute step)
- [ ] **PROMPT-02**: System prompt enforces: Australian English, no em/en dashes as separators, return only raw JSON (Structured Outputs handles this), ISO 27001 only, no fabricated signals

### FILE STRUCTURE

- [ ] **FILES-01**: Project follows the structure: `Mid-Market/scripts/` (5 Python scripts + utils), `Mid-Market/prompt_template.md`, `Mid-Market/requirements.txt`, `.github/workflows/campaign.yml`

---

## v2 Requirements (Deferred)

- **Chorus company-name search fallback** — `v3/engagements` API search by company name as a third source for conversation IDs (beyond regex + `INPUT_CHORUS_IDS`); deferred until regex coverage is validated
- **Automated re-run trigger** — Make.com scenario to automatically re-dispatch failed contacts from the DLQ artifact
- **Batch backfill workflow** — Separate GitHub Actions workflow for processing a CSV list of contacts (not single-contact `workflow_dispatch`)
- **Subject lines 5–7 and emails 5–7** — Extend from 4 to 7 emails per the rebuild-prompt.md schema once 4-email sequence is validated with SDRs
- **Personalisation token enrichment** — External live research tokens (ZoomInfo signals, LinkedIn events) injected as additional `{{token.campaign.*}}` values
- **HubSpot list auto-management** — Automated removal of processed contacts from trigger list after successful generation

---

## Out of Scope

- Multi-language support — English/Australian English only; no i18n framework needed
- Email sending — pipeline generates and stores content in HubSpot; SDR sends manually
- Reply handling / inbox monitoring — outbound generation only
- Real-time streaming responses — batch processing per contact trigger
- Zoho CRM or other CRM integrations — HubSpot only for v1
- Make.com scenario code management — documented but not version-controlled
- A/B testing framework — prompt iteration happens through `prompt_template.md` edits, not a testing framework

---

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SETUP-01 | Phase 0: Pre-Build Setup | Pending |
| SETUP-02 | Phase 0: Pre-Build Setup | Pending |
| SETUP-03 | Phase 0: Pre-Build Setup | Pending |
| SETUP-04 | Phase 0: Pre-Build Setup | Pending |
| TRIGGER-01 | Phase 0: Pre-Build Setup | Pending |
| PIPE-01 | Phase 1: Core Pipeline Build | Pending |
| PIPE-02 | Phase 1: Core Pipeline Build | Pending |
| PIPE-03 | Phase 1: Core Pipeline Build | Pending |
| PIPE-04 | Phase 1: Core Pipeline Build | Pending |
| PIPE-05 | Phase 1: Core Pipeline Build | Pending |
| FETCH-01 | Phase 1: Core Pipeline Build | Pending |
| FETCH-02 | Phase 1: Core Pipeline Build | Pending |
| FETCH-03 | Phase 1: Core Pipeline Build | Pending |
| TOKEN-01 | Phase 1: Core Pipeline Build | Pending |
| GEN-01 | Phase 1: Core Pipeline Build | Pending |
| GEN-02 | Phase 1: Core Pipeline Build | Pending |
| GEN-03 | Phase 1: Core Pipeline Build | Pending |
| GEN-04 | Phase 1: Core Pipeline Build | Pending |
| WRITE-01 | Phase 1: Core Pipeline Build | Pending |
| WRITE-02 | Phase 1: Core Pipeline Build | Pending |
| ERR-01 | Phase 1: Core Pipeline Build | Pending |
| ERR-02 | Phase 1: Core Pipeline Build | Pending |
| ERR-03 | Phase 1: Core Pipeline Build | Pending |
| PROMPT-01 | Phase 1: Core Pipeline Build | Pending |
| PROMPT-02 | Phase 1: Core Pipeline Build | Pending |
| FILES-01 | Phase 1: Core Pipeline Build | Pending |
| TRIGGER-02 | Phase 1: Core Pipeline Build | Pending |

**Coverage:** 27/27 v1 requirements mapped

---

*Generated: 2026-06-12 | Milestone: v1*
