# Staff Domain Mid-Market Enterprise Outreach Automation

## What This Is

A GitHub Actions pipeline that generates personalised AI-driven enterprise outreach campaigns for Staff Domain's mid-market and enterprise sales contacts (500+ headcount Australian companies). When a contact is added to a designated HubSpot list, Make.com triggers the pipeline, which fetches full CRM context and Chorus AI call transcripts, then uses Claude to generate a 4-email cold sequence and SDR call notes — all written back to HubSpot automatically.

## Core Value

Generate credible, insight-led enterprise outreach at scale without manual research or copywriting — so Staff Domain's enterprise team can run high-quality multi-threaded campaigns against large accounts without the per-contact effort.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Make.com trigger fires GitHub Actions `workflow_dispatch` with `contact_id` and `contact_email` when a contact is added to a HubSpot list
- [ ] `fetch_hubspot.py` retrieves contact properties, email/meeting engagement history (12 months), associated contacts, deal history, and Chorus conversation IDs from HubSpot
- [ ] `fetch_chorus.py` fetches call transcripts from Chorus AI; silent fallback on 404/401/timeout
- [ ] `compute_campaign_tokens.py` computes runtime campaign tokens (current date, timing context, days to deadline)
- [ ] `generate_campaign.py` builds the full prompt from the Staff Domain enterprise engagement template, calls Claude API, and parses JSON output containing 4 emails + SDR call notes
- [ ] `write_hubspot.py` writes generated email subjects/bodies and SDR notes as HubSpot contact properties, and creates a rich HTML note on the contact record
- [ ] All scripts implement exponential backoff retry with tenacity (retry on 429/5xx; fail fast on 4xx)
- [ ] On failure: DLQ record written, `failed_contacts.json` uploaded as artifact, MS Teams/Slack webhook notification sent
- [ ] GitHub Actions workflow orchestrates all steps, passes data via `$RUNNER_TEMP` JSON files, uploads `campaign_output.json` as artifact (7-day retention)
- [ ] `prompt_template.md` uses the Staff Domain Enterprise Account Engagement Prompt (single-pass) as the AI instruction, with `{{token.*}}` placeholder substitution
- [ ] HubSpot custom properties created: `subject_1`–`subject_7`, `email_1`–`email_7`, `sd_mm_sdr_notes`, `sd_mm_generated_date`

### Out of Scope

- Multi-language support — English/Australian English only for initial build
- Inbound/reply handling — pipeline is outbound generation only
- Real-time streaming — batch processing per contact trigger
- Custom Make.com scenario UI — Make.com config is documented but not code-managed
- CRM write-back beyond HubSpot — Zoho and other CRMs are out of scope for v1

## Context

- **Campaign type:** Top-of-funnel enterprise cold outreach for Staff Domain (Australian offshore staffing, ISO 27001 certified, Philippines + South Africa delivery)
- **Target accounts:** 500+ headcount Australian companies across financial services, healthcare, professional services, tech/SaaS, retail/telco, construction/engineering
- **AI prompt:** The `staff_domain_enterprise_single_prompt.md` file contains the full single-pass enterprise engagement prompt — it governs account classification (Track A/B), buying committee mapping, signal research framing, per-persona angles, and the 4-email sequence format
- **Architecture reference:** `rebuild-prompt.md` contains the proven system architecture template this project implements
- **Existing HubSpot integration:** Contact uses HubSpot MCP for reading — the pipeline uses the HubSpot REST API + SDK for writes
- **Chorus AI:** Token-based auth (`Token XXXXXXXX` header); conversation IDs sourced from meeting notes regex + company-name search
- **Python stack:** 3.12, `hubspot-api-client>=12.0.0`, `requests>=2.32.0`, `beautifulsoup4>=4.12.0`, `anthropic>=0.109.0`, `tiktoken>=0.7.0`, `tenacity>=9.0.0`
- **GitHub repo:** `staffdomain-devops/Mid-Market` (https://github.com/staffdomain-devops/Mid-Market)

## Constraints

- **Tech Stack:** Python 3.12 on `ubuntu-latest` GitHub Actions runner — no Node.js or other runtimes
- **API secrets:** `HUBSPOT_API_KEY`, `CHORUS_API_TOKEN`, `ANTHROPIC_API_KEY`, `TEAMS_WEBHOOK_URL` stored as GitHub Actions secrets
- **HubSpot limits:** Engagements API v1 for note creation; contacts v3 for property updates; rate-limit retry required
- **Claude output:** Must return raw JSON matching the defined schema (subject/body for 4 emails + sdr_call_notes object); max_tokens=16384 on `claude-sonnet-4-6`
- **Prompt guardrails:** ISO 27001 only (no SOC 2/HIPAA/PCI); no em dashes; Australian English; no fabricated signals or unsupported saving figures
- **Data flow:** Scripts communicate exclusively via JSON files in `$RUNNER_TEMP` — no shared memory or direct function calls between steps

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| GitHub Actions as orchestrator | Provides audit trail, artifact storage, free CI/CD minutes, secrets management, and retry-on-rerun without extra infrastructure | — Pending |
| `$RUNNER_TEMP` for inter-step data | Isolates each script, avoids environment variable size limits for large JSON payloads | — Pending |
| Make.com as external trigger | Avoids polling; HubSpot list membership webhook is natively supported in Make.com | — Pending |
| Staff Domain single-pass prompt | Combines account research brief + email sequence in one Claude call to reduce latency and API cost | — Pending |
| Tenacity over built-in SDK retry | Allows unified retry policy across HubSpot SDK, Anthropic SDK, and requests; honours `Retry-After` headers | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-06-12 after initialization*
