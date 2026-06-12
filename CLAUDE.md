# Staff Domain Mid-Market Enterprise Outreach Automation

## Project

GitHub Actions pipeline that generates personalised AI-driven enterprise outreach campaigns for Staff Domain. When a contact is added to a HubSpot list, Make.com triggers the pipeline, which fetches CRM context + Chorus AI transcripts, calls Claude to generate a 4-email sequence + SDR call notes, and writes everything back to HubSpot.

**Repo:** `staffdomain-devops/Mid-Market` | **Working directory:** `Mid-Market/`

## GSD Workflow

This project uses GSD (Get Shit Done) for planning and execution.

- Plans live in `.planning/`
- Run `/gsd-progress` to see current state and advance the workflow
- Run `/gsd-plan-phase 0` to plan Phase 0: Pre-Build Setup
- Run `/gsd-plan-phase 1` to plan Phase 1: Core Pipeline Build
- Run `/gsd-execute-phase <N>` to execute a planned phase

**Mode:** YOLO — plans auto-execute without manual step confirmations.

## Architecture

```
Make.com (HubSpot list watch)
    ↓ workflow_dispatch
GitHub Actions (.github/workflows/campaign.yml)
    ↓ step 1: fetch_hubspot.py    → $RUNNER_TEMP/hubspot_contact.json
    ↓ step 2: fetch_chorus.py     → $RUNNER_TEMP/chorus_transcripts.json
    ↓ step 3: compute_campaign_tokens.py → $RUNNER_TEMP/campaign_tokens.json
    ↓ step 4: generate_campaign.py → $RUNNER_TEMP/campaign_output.json
    ↓ step 5: write_hubspot.py    → HubSpot contact properties + note
    ↓ always: upload campaign_output.json artifact
    ↓ on failure: upload failed_contacts.json + Teams notification
```

## File Structure

```
Mid-Market/
├── scripts/
│   ├── utils.py                    # Shared retry logic and DLQ writer
│   ├── fetch_hubspot.py
│   ├── fetch_chorus.py
│   ├── compute_campaign_tokens.py
│   ├── generate_campaign.py
│   └── write_hubspot.py
├── prompt_template.md              # Staff Domain enterprise engagement prompt
└── requirements.txt

.github/workflows/
└── campaign.yml
```

## Critical Implementation Rules

These are non-negotiable — getting them wrong causes silent failures or corrupt CRM state:

1. **`max_retries=0` on Anthropic client** — tenacity handles all retries; SDK + tenacity = double retry causing 10-18 min silent hangs
2. **Structured Outputs API for Claude** — use `output_config` with `json_schema`; eliminates JSON fence wrapping
3. **HubSpot `Retry-After` is in milliseconds** — divide by 1000 in `RetryAfterWait`; not doing this = 2.7-hour stalls
4. **Check `stop_reason == "max_tokens"` before parsing** — truncation looks identical to fence errors
5. **DLQ sentinel write at script start** — each script calls `write_dlq(..., retry_count=0)` before main logic; crashes at import = no DLQ file
6. **HubSpot v3 Notes API** — `POST /crm/v3/objects/notes` with association typeId 202; NOT v1 Engagements (deprecated)
7. **`actions/upload-artifact@v4`** — v3 and earlier were retired Feb 2025
8. **Teams webhook = Power Automate Workflow URL** — O365 Connectors retired March 31 2026

## Python Stack

```
python: "3.12"
anthropic>=0.109.0       # NOT 0.30.0 — stale
hubspot-api-client>=12.0.0
requests>=2.32.0
beautifulsoup4>=4.12.0
tiktoken>=0.7.0
tenacity>=9.0.0
```

## Secrets Required

| Secret | Description |
|--------|-------------|
| `HUBSPOT_API_KEY` | HubSpot Private App token (7 scopes — see REQUIREMENTS.md SETUP-03) |
| `CHORUS_API_TOKEN` | Format: `Token XXXXXXXX` |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `TEAMS_WEBHOOK_URL` | Power Automate Workflow URL (NOT O365 Connector webhook) |

## HubSpot Custom Properties

Create in HubSpot Settings > Properties > Contact before first run:

| Property | Type |
|----------|------|
| `subject_1` – `subject_7` | Single-line text |
| `email_1` – `email_7` | Multi-line text |
| `sd_mm_sdr_notes` | Multi-line text |
| `sd_mm_generated_date` | Date |

## AI Prompt

`prompt_template.md` implements the Staff Domain Enterprise Account Engagement Prompt (single-pass). It governs:
- Account classification (Track A = already offshoring; Track B = not yet)
- Buying committee mapping (economic buyer, sponsor, CHRO, CISO, procurement, IR)
- External signal research framing
- Per-persona angles
- 4-email cold sequence format

Guardrails (hard-coded in prompt, never violate):
- ISO 27001 only — never claim SOC 2, HIPAA, PCI DSS, ISO 9001
- Never fabricate a signal or unsupported saving figure
- No em/en dashes — Australian English
- Soft CTA only — never hard-close in cold email

## Planning Docs

| Artifact | Location |
|----------|----------|
| Project context | `.planning/PROJECT.md` |
| Config | `.planning/config.json` |
| Requirements | `.planning/REQUIREMENTS.md` |
| Roadmap | `.planning/ROADMAP.md` |
| Research | `.planning/research/` |
| State | `.planning/STATE.md` |
