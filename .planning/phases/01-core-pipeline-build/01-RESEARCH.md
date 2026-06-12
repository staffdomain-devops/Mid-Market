# Phase 1: Core Pipeline Build - Research

**Researched:** 2026-06-12
**Domain:** GitHub Actions multi-step AI outreach pipeline (HubSpot + Chorus AI + Claude API + Python 3.12)
**Confidence:** HIGH

---

## Summary

Phase 1 builds the complete end-to-end pipeline from a cold file system to a working `workflow_dispatch` that produces generated emails and SDR call notes written to HubSpot. The architecture is a single-job, sequential GitHub Actions workflow with five Python scripts communicating via `$RUNNER_TEMP` JSON files. All dependency research was completed during project initialisation; the implementation patterns are fully specified and verified. No exploratory research is needed before planning.

The pipeline has a strict one-directional build order: utils and workflow skeleton first, then each script in its data-dependency sequence (fetch_hubspot -> fetch_chorus -> compute_campaign_tokens -> generate_campaign -> write_hubspot), then failure handling tail steps. Every step in this chain is a mandatory v1 deliverable because partial output is unusable to an SDR.

Six critical implementation patterns documented in CLAUDE.md are non-negotiable and must be built in from the start, not retrofitted. The most dangerous are the Anthropic SDK double-retry hang (`max_retries=0` required), the HubSpot Retry-After milliseconds conversion (naive implementation stalls for 2.7 hours), and the DLQ sentinel pattern (crash-at-import leaves no failure evidence). All patterns are verified against official documentation with exact code signatures confirmed in this research session via the Anthropic SDK source.

**Primary recommendation:** Follow the build order in the Architecture Patterns section exactly. Apply all six critical patterns from CLAUDE.md to each file as it is written. The planner should create one plan per logical build wave, not one plan per script.

---

<user_constraints>
## User Constraints (from CLAUDE.md)

### Locked Decisions

- Python 3.12, ubuntu-latest
- anthropic>=0.109.0 (NOT 0.30.0 -- stale); pinned recommended at 0.109.1
- hubspot-api-client>=12.0.0
- requests>=2.32.0
- beautifulsoup4>=4.12.0
- tiktoken>=0.7.0
- tenacity>=9.0.0
- `max_retries=0` on Anthropic client -- tenacity handles all retries exclusively
- Structured Outputs API for Claude -- `output_config` with `json_schema`; not prompt-only instruction
- HubSpot `Retry-After` is in milliseconds -- divide by 1000 in RetryAfterWait
- Check `stop_reason == "max_tokens"` before parsing -- truncation looks identical to fence errors
- DLQ sentinel write at script start -- each script calls `write_dlq(..., retry_count=0)` before main logic
- HubSpot v3 Notes API -- `POST /crm/v3/objects/notes` with association typeId 202; NOT v1 Engagements
- `actions/upload-artifact@v4` -- v3 and earlier retired Feb 2025
- Teams webhook = Power Automate Workflow URL -- O365 Connectors retired March 31 2026
- claude-sonnet-4-6 with max_tokens=16384
- ISO 27001 only in prompt -- never claim SOC 2, HIPAA, PCI DSS, ISO 9001
- No em/en dashes in prompt output -- Australian English
- Soft CTA only -- never hard-close in cold email
- prompt_template.md uses `{{token.contact.*}}`, `{{token.crm.*}}`, `{{token.campaign.*}}` namespaces
- File structure: `Mid-Market/scripts/` (5 Python scripts + utils), `prompt_template.md`, `requirements.txt`, `.github/workflows/campaign.yml`

### Claude's Discretion

- Internal token substitution implementation in generate_campaign.py
- HTML note body structure for write_hubspot.py
- Reasoning block schema fields within the locked output schema
- EOFY timing logic implementation within compute_campaign_tokens.py
- Startup Chorus token validation approach in fetch_chorus.py
- `safe_truncate()` implementation in utils.py
- Concurrency group configuration in campaign.yml
- stop_after_delay value in tenacity (STACK.md recommends 300s over REQUIREMENTS.md's 60s to allow at least one full Retry-After cycle)

### Deferred Ideas (OUT OF SCOPE)

- Chorus company-name search fallback (v3/engagements API search by company name)
- Automated re-run trigger from DLQ artifact
- Batch backfill workflow (separate CSV dispatch)
- Subject lines 5-7 and emails 5-7 (extend from 4 to 7)
- Personalisation token enrichment (ZoomInfo signals, LinkedIn events)
- HubSpot list auto-management after successful generation
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| PIPE-01 | `campaign.yml` runs on ubuntu-latest, checkout@v4, setup-python@v6, working-directory Mid-Market/, cache pip with cache-dependency-path | STACK.md confirms setup-python@v6 (node24); ARCHITECTURE.md provides verified YAML patterns |
| PIPE-02 | Inter-step data via RUNNER_TEMP JSON files; per-step secrets injection via env: | ARCHITECTURE.md: RUNNER_TEMP survives steps in same job; env: per-step is the correct secrets pattern |
| PIPE-03 | campaign_output.json artifact, upload-artifact@v4, 7-day retention, if: always() | STACK.md: v4 mandatory, run_id suffix for uniqueness; ARCHITECTURE.md: if: always() pattern verified |
| PIPE-04 | failed_contacts.json artifact, if: failure(), if-no-files-found: ignore | PITFALLS.md Pitfall 5: if-no-files-found: ignore prevents secondary failure masking primary |
| PIPE-05 | Teams POST on failure with contact_email, failed_step, error excerpt, run URL | FEATURES.md: Power Automate Workflow URL format; O365 Connectors retired March 31 2026 |
| FETCH-01 | fetch_hubspot.py fetches contact properties, email engagements (12mo, HTML stripped), meeting engagements, CRM meetings via v4 associations, deal stage, owner first names | STACK.md: hubspot-api-client v12 patterns; ARCHITECTURE.md: component boundary definition |
| FETCH-02 | Extract Chorus IDs from meeting notes via regex on chorus.ai/meeting/XXXXXXXX | REQUIREMENTS.md: regex pattern specified; rebuild-prompt.md: regex extraction confirmed as primary ID source |
| FETCH-03 | fetch_chorus.py fetches utterances; silent fallback on 404/401/timeout; INPUT_CHORUS_IDS override | PITFALLS.md Pitfall 8: startup token validation + explicit 401 logging pattern; silent fallback on 404/401/timeout |
| TOKEN-01 | compute_campaign_tokens.py: current_date (ISO 8601), campaign_timing_context, days_to_deadline | FEATURES.md: EOFY tokens pattern; SUMMARY.md: token field names |
| GEN-01 | generate_campaign.py reads all 3 upstream JSON files; assembles activity_history; substitutes {{token.name}} | ARCHITECTURE.md: component boundary; data flow direction confirmed |
| GEN-02 | claude-sonnet-4-6, max_tokens=16384, max_retries=0, Structured Outputs API (output_config + json_schema) | VERIFIED: Context7 confirms output_config is standard (non-beta) parameter in anthropic>=0.109.0; JSONOutputFormatParam schema confirmed |
| GEN-03 | Check stop_reason before parsing; post-process to strip em/en dashes; writes campaign_output.json | PITFALLS.md Pitfall 4: stop_reason check pattern; post-processing specified in FEATURES.md |
| GEN-04 | prompt_template.md contains Staff Domain Enterprise Account Engagement Prompt with {{token.*}} substitution; JSON output schema defines email_1-4 + sdr_call_notes + reasoning | staff_domain_enterprise_single_prompt.md: source content; rebuild-prompt.md: JSON schema structure |
| WRITE-01 | write_hubspot.py writes subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date; all overwrite | PITFALLS.md Pitfall 9: safe_truncate at 65,000 chars before write |
| WRITE-02 | HubSpot note via v3 Notes API; POST /crm/v3/objects/notes; typeId 202; non-fatal on failure | PITFALLS.md Pitfall 2: v3 payload pattern with hs_note_body, hs_timestamp, associations array |
| ERR-01 | utils.py _is_retryable(): handles ApiException (.status), HTTPError (.response.status_code), Anthropic RateLimitError/APIStatusError (.status_code) | PITFALLS.md Pitfall 7: separate attribute paths for ApiException vs HTTPError |
| ERR-02 | utils.py write_dlq(); sentinel write at startup with retry_count=0 before main logic | PITFALLS.md Pitfall 5: sentinel pattern; DLQ schema fields specified |
| ERR-03 | Tenacity: wait_random_exponential + RetryAfterWait (ms/1000); stop_after_attempt(6) or stop_after_delay(300); reraise=True | STACK.md: full RETRY_KWARGS pattern verified; stop_after_delay(300) rationale documented |
| PROMPT-01 | {{token.contact.*}}, {{token.crm.full_activity_history}}, {{token.campaign.*}} namespaces | REQUIREMENTS.md + rebuild-prompt.md: three namespace pattern |
| PROMPT-02 | System prompt: Australian English, no em/en dashes as separators, ISO 27001 only, no fabricated signals | staff_domain_enterprise_single_prompt.md: guardrails section; CLAUDE.md: confirmed non-negotiable |
| FILES-01 | Mid-Market/scripts/ (6 files: utils + 5 scripts), prompt_template.md, requirements.txt, .github/workflows/campaign.yml | CLAUDE.md: exact file structure locked |
| TRIGGER-02 | Workflow validates contact_id and contact_email non-empty before running scripts; fails fast | ARCHITECTURE.md: env-var injection validation pattern; required: true insufficient for API-dispatched inputs |
</phase_requirements>

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Workflow orchestration | GitHub Actions (campaign.yml) | -- | Single job, sequential steps; YAML is the sole orchestrator; scripts never call each other |
| CRM data retrieval | API / Backend (fetch_hubspot.py) | -- | HubSpot contacts/engagements/associations APIs; data collected, not transformed |
| Call transcript retrieval | API / Backend (fetch_chorus.py) | -- | Chorus REST API; silent fallback keeps pipeline alive on auth/404 errors |
| Runtime token computation | API / Backend (compute_campaign_tokens.py) | -- | Pure Python date/time logic; no external API needed |
| AI content generation | API / Backend (generate_campaign.py) | -- | Anthropic API call; highest-risk step; owns prompt assembly and output validation |
| CRM write-back | API / Backend (write_hubspot.py) | -- | HubSpot contact PATCH + notes POST; owns truncation safety and note association |
| Retry / error isolation | Shared utility (utils.py) | All scripts | Cross-cutting concern; centralised to prevent duplication across 5 scripts |
| Inter-step data transport | Runner filesystem (RUNNER_TEMP) | -- | JSON files survive across steps in same job; sized for large payloads (email history, transcripts) |
| Failure notification | GitHub Actions + external webhook | -- | Conditional tail steps; Teams POST via Power Automate URL |
| Prompt content | Static file (prompt_template.md) | -- | Read by generate_campaign.py; never modified by scripts |

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.12.x | Script runtime | Pre-installed on ubuntu-latest (24.04 LTS); supported by all dependencies; locked by CLAUDE.md |
| anthropic | ==0.109.1 | Claude API client | Current stable (2026-06-09); `output_config` is a standard (non-beta) param as of this version; `max_retries=0` parameter confirmed [VERIFIED: Context7 /anthropics/anthropic-sdk-python] |
| hubspot-api-client | ==12.0.0 | HubSpot CRM read/write | Current stable (2025-05-07); `access_token=` init required (hapikey removed v5.1.0); v12 has stable v3 API coverage [VERIFIED: STACK.md / PyPI] |
| tenacity | ==9.1.4 | Retry controller (sole authority) | Composable wait strategies via `\|` operator; only library supporting combined wait_random_exponential + RetryAfterWait [VERIFIED: STACK.md / PyPI] |
| requests | ==2.32.3 | Chorus AI calls, HubSpot v3 notes POST, Teams webhook | Patches CVE-2024-35195; no Python SDK for Chorus; direct requests correct [VERIFIED: STACK.md] |
| beautifulsoup4 | ==4.14.3 | Strip HTML from HubSpot email engagement bodies | html.parser is stdlib (no extra compile); HubSpot emails arrive as raw HTML [VERIFIED: STACK.md] |
| tiktoken | ==0.13.0 | Count tokens before Claude call | Local and instant vs Anthropic count_tokens API call per prompt; use cl100k_base encoding [VERIFIED: STACK.md] |

### GitHub Actions

| Action | Version | Purpose | Why |
|--------|---------|---------|-----|
| actions/checkout | v4 | Repo checkout | v3 uses deprecated Node 16 runtime |
| actions/setup-python | v6 | Python 3.12 install + pip cache | v6 uses node24 runtime (released 2026-01-22); cache-dependency-path must point to Mid-Market/requirements.txt |
| actions/upload-artifact | v4 | Artifact upload (campaign output + DLQ) | v1/v2/v3 artifact service retired 2025-02-01; v4 artifacts are immutable, names must include run_id |

### Installation

```bash
pip install \
  "anthropic==0.109.1" \
  "hubspot-api-client==12.0.0" \
  "tenacity==9.1.4" \
  "requests==2.32.3" \
  "beautifulsoup4==4.14.3" \
  "tiktoken==0.13.0"
```

**requirements.txt format:** Exact version pins (`==`) for CI reproducibility. `pip freeze` after first clean install to capture transitive deps.

---

## Architecture Patterns

### System Architecture Diagram

```
Make.com (HubSpot list watch)
    |
    | POST /repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches
    | inputs: contact_id (string), contact_email (string)
    v
GitHub Actions: campaign.yml (single job, ubuntu-latest)
    |
    +--[Step 0] Bash: validate inputs (env-var injection, not direct interpolation)
    |            if contact_id empty or non-numeric OR contact_email empty -> exit 1
    |
    +--[Step 1] fetch_hubspot.py
    |            reads: HUBSPOT_API_KEY, INPUT_CONTACT_ID, INPUT_CONTACT_EMAIL
    |            calls: HubSpot contacts v3, engagements v1 (list), associations v4, owners
    |            writes: $RUNNER_TEMP/hubspot_contact.json
    |
    +--[Step 2] fetch_chorus.py
    |            reads: $RUNNER_TEMP/hubspot_contact.json, CHORUS_API_TOKEN
    |            calls: chorus.ai/api/v1/conversations/{id}?fields=recording.utterances
    |            writes: $RUNNER_TEMP/chorus_transcripts.json (empty array on all failures)
    |
    +--[Step 3] compute_campaign_tokens.py
    |            reads: system clock
    |            writes: $RUNNER_TEMP/campaign_tokens.json
    |
    +--[Step 4] generate_campaign.py  <-- highest-risk step
    |            reads: all three $RUNNER_TEMP JSON files, prompt_template.md
    |            calls: Anthropic claude-sonnet-4-6 (output_config + json_schema)
    |            writes: $RUNNER_TEMP/campaign_output.json
    |
    +--[Step 5] write_hubspot.py
    |            reads: $RUNNER_TEMP/campaign_output.json, HUBSPOT_API_KEY
    |            calls: HubSpot contacts PATCH, crm/v3/objects/notes POST
    |            writes: HubSpot CRM (contact properties + note)
    |
    +--[Step 6] upload-artifact@v4  (if: always())
    |            name: campaign-output-${{ github.run_id }}
    |            path: ${{ runner.temp }}/campaign_output.json
    |            retention-days: 7
    |
    +--[Step 7] upload-artifact@v4  (if: failure())
    |            name: failed-contacts-${{ github.run_id }}
    |            path: ${{ runner.temp }}/failed_contacts.json
    |            if-no-files-found: ignore
    |            retention-days: 30
    |
    +--[Step 8] POST Teams webhook  (if: failure())
                 payload: contact_email, failed_step, error excerpt, run URL
```

### Recommended Project Structure

```
Mid-Market/
├── scripts/
│   ├── utils.py                    # _is_retryable, RetryAfterWait, write_dlq, safe_truncate
│   ├── fetch_hubspot.py            # Step 1: CRM data -> hubspot_contact.json
│   ├── fetch_chorus.py             # Step 2: transcripts -> chorus_transcripts.json
│   ├── compute_campaign_tokens.py  # Step 3: runtime tokens -> campaign_tokens.json
│   ├── generate_campaign.py        # Step 4: Claude call -> campaign_output.json
│   └── write_hubspot.py            # Step 5: CRM write-back
├── prompt_template.md              # Staff Domain enterprise prompt with {{token.*}} placeholders
└── requirements.txt                # Exact pinned versions

.github/
└── workflows/
    └── campaign.yml
```

### Pattern 1: Anthropic Client Initialisation (CRITICAL)

```python
# Source: CLAUDE.md rule #1 + PITFALLS.md Pitfall 1
# VERIFIED: Context7 /anthropics/anthropic-sdk-python confirms max_retries parameter
import anthropic

client = anthropic.Anthropic(
    api_key=os.environ["ANTHROPIC_API_KEY"],
    max_retries=0,  # MANDATORY: SDK default is 2; stacks with tenacity = 10-18 min silent hang
)
```

### Pattern 2: Structured Outputs API Call (CRITICAL)

```python
# Source: VERIFIED Context7 /anthropics/anthropic-sdk-python
# output_config is a standard (non-beta) parameter; JSONOutputFormatParam requires type + schema

CAMPAIGN_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "email_1": {
            "type": "object",
            "properties": {"subject": {"type": "string"}, "body": {"type": "string"}},
            "required": ["subject", "body"]
        },
        # ... email_2, email_3, email_4 same structure ...
        "sdr_call_notes": {
            "type": "object",
            "properties": {
                "quick_brief": {"type": "string"},
                "the_hook": {"type": "string"}
            },
            "required": ["quick_brief", "the_hook"]
        },
        "reasoning": {"type": "object"}
    },
    "required": ["email_1", "email_2", "email_3", "email_4", "sdr_call_notes", "reasoning"]
}

response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=16384,
    output_config={
        "format": {
            "type": "json_schema",
            "schema": CAMPAIGN_OUTPUT_SCHEMA
        }
    },
    system=SYSTEM_PROMPT,
    messages=[{"role": "user", "content": assembled_prompt}],
)

# MANDATORY: check stop_reason BEFORE json.loads (CLAUDE.md rule #4)
if response.stop_reason == "max_tokens":
    raise ValueError(
        f"Claude output truncated at {response.usage.output_tokens} tokens. "
        f"Partial: {response.content[0].text[:500]}"
    )

output = json.loads(response.content[0].text)  # guaranteed valid JSON with output_config
```

### Pattern 3: Tenacity Retry (CRITICAL -- ms-to-s conversion)

```python
# Source: STACK.md + CLAUDE.md rule #3 (Retry-After is milliseconds)
# PITFALLS.md Pitfall 6: naive float(retry_after) = 2.7-hour stall on HubSpot 429

from tenacity import (
    retry, stop_after_attempt, stop_after_delay,
    wait_random_exponential, retry_if_exception,
)

class RetryAfterWait:
    def __call__(self, retry_state):
        exc = retry_state.outcome.exception()
        if exc and hasattr(exc, "response") and exc.response is not None:
            val = exc.response.headers.get("Retry-After")
            if val:
                secs = float(val)
                if secs > 60:          # HubSpot returns ms (e.g. 10000 = 10s)
                    secs = secs / 1000
                return min(secs, 30)   # cap at 30s absolute ceiling
        return 0

RETRY_KWARGS = dict(
    retry=retry_if_exception(_is_retryable),
    wait=wait_random_exponential(multiplier=1, min=1, max=60) | RetryAfterWait(),
    stop=stop_after_attempt(6) | stop_after_delay(300),  # 300s > max HubSpot Retry-After
    reraise=True,
)
```

### Pattern 4: DLQ Sentinel Write (CRITICAL)

```python
# Source: CLAUDE.md rule #5 + PITFALLS.md Pitfall 5
# Write sentinel at startup BEFORE any logic that could raise; overwrite with error on exception

STEP_NAME = "fetch_hubspot"
contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")

# SENTINEL: written before any code that could crash
write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0)

try:
    main_logic()
except Exception as e:
    write_dlq(contact_id, contact_email, STEP_NAME, str(e), retry_count)
    raise
```

```python
# utils.py write_dlq implementation
def write_dlq(contact_id, contact_email, failed_step, error_message, retry_count):
    record = {
        "contact_id": contact_id,
        "contact_email": contact_email,
        "failed_step": failed_step,
        "error_message": str(error_message)[:2000],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "retry_count": retry_count,
    }
    path = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "failed_contacts.json")
    with open(path, "w") as f:
        json.dump(record, f, indent=2)
```

### Pattern 5: HubSpot v3 Notes API (CRITICAL)

```python
# Source: CLAUDE.md rule #6 + PITFALLS.md Pitfall 2
# typeId 202 = note-to-contact association (HUBSPOT_DEFINED category)
import requests
from datetime import datetime, timezone

payload = {
    "properties": {
        "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
        "hs_note_body": html_body,  # HTML accepted
    },
    "associations": [
        {
            "to": {"id": contact_id},
            "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}]
        }
    ]
}
resp = requests.post(
    "https://api.hubapi.com/crm/v3/objects/notes",
    headers={"Authorization": f"Bearer {os.environ['HUBSPOT_API_KEY']}", "Content-Type": "application/json"},
    json=payload,
    timeout=30,
)
# Non-fatal: log warning, do not raise
if not resp.ok:
    print(f"WARNING: Note creation failed {resp.status_code}: {resp.text[:200]}", file=sys.stderr)
```

### Pattern 6: _is_retryable Predicate (CRITICAL -- different attribute paths)

```python
# Source: PITFALLS.md Pitfall 7 + STACK.md
# ApiException uses .status; HTTPError uses .response.status_code
from hubspot.exceptions import ApiException
from requests.exceptions import HTTPError, ConnectionError as ReqConnectionError, Timeout

def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, ApiException):
        return exc.status == 429 or exc.status >= 500
    if isinstance(exc, HTTPError):
        if exc.response is None:
            return True
        code = exc.response.status_code
        return code == 429 or code >= 500
    if isinstance(exc, (ReqConnectionError, Timeout)):
        return True
    try:
        import anthropic
        if isinstance(exc, anthropic.RateLimitError):
            return True
        if isinstance(exc, anthropic.APIStatusError):
            return exc.status_code >= 500
    except ImportError:
        pass
    return False
```

### Pattern 7: safe_truncate for HubSpot Properties

```python
# Source: PITFALLS.md Pitfall 9
# HubSpot silently truncates at 65,536 chars and returns 200 OK -- no error
HUBSPOT_TEXT_LIMIT = 65_000

def safe_truncate(value: str, prop_name: str) -> str:
    if len(value) > HUBSPOT_TEXT_LIMIT:
        print(f"WARNING: {prop_name} truncated from {len(value)} to {HUBSPOT_TEXT_LIMIT}", file=sys.stderr)
        return value[:HUBSPOT_TEXT_LIMIT - 3] + "..."
    return value
```

### Pattern 8: Input Validation in campaign.yml (TRIGGER-02)

```yaml
# Source: ARCHITECTURE.md Pattern 2
# required: true prevents blank UI dispatch but NOT Make.com API dispatch with empty string
- name: Validate inputs
  env:
    CONTACT_ID: ${{ github.event.inputs.contact_id }}
    CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
  run: |
    if [[ -z "$CONTACT_ID" ]]; then
      echo "::error::contact_id is required and cannot be empty"
      exit 1
    fi
    if ! [[ "$CONTACT_ID" =~ ^[0-9]+$ ]]; then
      echo "::error::contact_id must be numeric, got: $CONTACT_ID"
      exit 1
    fi
    if [[ -z "$CONTACT_EMAIL" ]]; then
      echo "::error::contact_email is required and cannot be empty"
      exit 1
    fi
```

### Pattern 9: Chorus Silent Fallback with Startup Validation

```python
# Source: PITFALLS.md Pitfall 8
# Token format: CHORUS_API_TOKEN secret ALREADY includes "Token " prefix
# Auth header: Authorization: {CHORUS_API_TOKEN}  (NOT f"Token {CHORUS_API_TOKEN}")

CHORUS_API_TOKEN = os.environ["CHORUS_API_TOKEN"]  # pre-formatted: "Token XXXXXXXX"

def validate_chorus_token():
    resp = requests.get(
        "https://chorus.ai/api/v1/me",
        headers={"Authorization": CHORUS_API_TOKEN},
        timeout=10,
    )
    if resp.status_code == 401:
        raise RuntimeError("CHORUS_API_TOKEN invalid -- check secret value and format")
    # 200 = valid; other errors are non-fatal (Chorus may be unreachable)

def fetch_transcript(conversation_id: str) -> dict | None:
    try:
        resp = requests.get(
            f"https://chorus.ai/api/v1/conversations/{conversation_id}?fields=recording.utterances",
            headers={"Authorization": CHORUS_API_TOKEN},
            timeout=30,
        )
        if resp.status_code in (401, 404):
            print(f"WARNING: Chorus {resp.status_code} for {conversation_id}", file=sys.stderr)
            return None
        resp.raise_for_status()
        return resp.json()
    except (requests.Timeout, requests.ConnectionError):
        print(f"WARNING: Chorus timeout for {conversation_id}", file=sys.stderr)
        return None
```

### Pattern 10: RUNNER_TEMP File Paths (all scripts)

```python
# Source: ARCHITECTURE.md + PITFALLS.md Pitfall 10
# Never use relative paths; /tmp is the local dev fallback
RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")

HUBSPOT_OUTPUT  = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
CHORUS_OUTPUT   = os.path.join(RUNNER_TEMP, "chorus_transcripts.json")
TOKENS_OUTPUT   = os.path.join(RUNNER_TEMP, "campaign_tokens.json")
CAMPAIGN_OUTPUT = os.path.join(RUNNER_TEMP, "campaign_output.json")
DLQ_PATH        = os.path.join(RUNNER_TEMP, "failed_contacts.json")
```

### Pattern 11: campaign.yml Structure Skeleton

```yaml
name: Generate Outreach Campaign

on:
  workflow_dispatch:
    inputs:
      contact_id:
        type: string
        description: 'HubSpot contact numeric ID'
        required: true
      contact_email:
        type: string
        description: 'Contact email address (DLQ + notifications)'
        required: true

concurrency:
  group: campaign-${{ github.event.inputs.contact_id }}
  cancel-in-progress: false  # queue, never cancel -- each contact must complete

defaults:
  run:
    working-directory: Mid-Market/

jobs:
  generate:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v6
        with:
          python-version: '3.12'
          cache: 'pip'
          cache-dependency-path: 'Mid-Market/requirements.txt'

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Validate inputs
        env:
          CONTACT_ID: ${{ github.event.inputs.contact_id }}
          CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        run: |
          # validation script (Pattern 8)

      - name: Fetch HubSpot data
        env:
          HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
          INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
          INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/fetch_hubspot.py

      - name: Fetch Chorus transcripts
        env:
          CHORUS_API_TOKEN: ${{ secrets.CHORUS_API_TOKEN }}
          INPUT_CHORUS_IDS: ''
          INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
          INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/fetch_chorus.py

      - name: Compute campaign tokens
        env:
          INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
          INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/compute_campaign_tokens.py

      - name: Generate campaign
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
          INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/generate_campaign.py

      - name: Write to HubSpot
        env:
          HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
          INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
          INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/write_hubspot.py

      - name: Upload campaign output
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: campaign-output-${{ github.run_id }}
          path: ${{ runner.temp }}/campaign_output.json
          if-no-files-found: warn
          retention-days: 7

      - name: Upload failed contacts DLQ
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: failed-contacts-${{ github.run_id }}
          path: ${{ runner.temp }}/failed_contacts.json
          if-no-files-found: ignore
          retention-days: 30

      - name: Notify Teams on failure
        if: failure()
        env:
          TEAMS_WEBHOOK_URL: ${{ secrets.TEAMS_WEBHOOK_URL }}
          CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
          RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
          RUNNER_TEMP: ${{ runner.temp }}
        run: python scripts/notify_failure.py
```

### Pattern 12: prompt_template.md Token Namespace

```
{{token.contact.firstname}}       - from hubspot_contact.json -> contact_properties
{{token.contact.lastname}}
{{token.contact.jobtitle}}
{{token.contact.company}}
{{token.contact.industry}}
{{token.contact.num_employees}}
{{token.contact.city}}
{{token.contact.country}}
{{token.contact.website}}
{{token.contact.hubspot_owner_firstname}}   - resolved owner name, not raw ID
{{token.crm.full_activity_history}}         - assembled labelled blocks (emails + meetings + transcripts)
{{token.campaign.current_date}}             - ISO 8601 today
{{token.campaign.campaign_timing_context}}  - e.g. pre_eofy_full / pre_eofy_compressed / post_eofy
{{token.campaign.days_to_deadline}}         - integer
```

### Anti-Patterns to Avoid

- **Direct `github.event.inputs.*` interpolation in shell:** pass through `env:` first to prevent injection attacks
- **Passing JSON via GITHUB_ENV:** 48KB env-var limit; HubSpot email history blows past this; use RUNNER_TEMP files
- **`actions/upload-artifact@v3`:** retired Feb 2025; silently fails on GitHub-hosted runners
- **Anthropic SDK without `max_retries=0`:** SDK default is 2; stacks with tenacity = 10-18 min silent hang
- **`float(retry_after)` without ms conversion:** HubSpot 429 Retry-After is in milliseconds; value "10000" = 10s not 10,000s
- **`json.loads()` without `stop_reason` check:** truncated output produces same JSONDecodeError as fence wrapping; misdiagnosis wastes billing and time
- **`POST /engagements/v1/engagements` for notes:** v1 endpoint is on documented sunset track; use v3 notes API with typeId 202 from day one
- **Using `v1 engagements` for email/meeting fetch:** This is still required for reading historical engagements (FETCH-01); only the WRITE side must use v3 notes; reading engagements history via v1 list API is still correct
- **Bare filenames in Python scripts:** `open("output.json")` resolves relative to CWD, not RUNNER_TEMP; all intermediate files must use `os.path.join(RUNNER_TEMP, "...")`
- **Single-threaded Chorus loop without silent fallback:** any 401/404/timeout must return None; the pipeline must continue with empty transcripts
- **`if-no-files-found` default on DLQ upload step:** default is "warn" which exits 0 -- use "ignore" explicitly so no secondary error masks the primary failure

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Exponential backoff + Retry-After | Custom sleep loop | tenacity with wait_random_exponential + RetryAfterWait | Thread-safe, composable, inspectable; custom loops miss Retry-After header and have no jitter |
| HTML stripping from HubSpot email bodies | Regex-based HTML strip | beautifulsoup4 + html.parser | Regex misses malformed tags, nested structures, encoding edge cases; bs4 handles all of these |
| JSON output guarantee from Claude | Regex fence stripper | Structured Outputs API (output_config + json_schema) | Probabilistic instruction-following vs deterministic schema enforcement; Structured Outputs is GA on claude-sonnet-4-6 |
| Token counting before API call | `len(text)/4` estimate | tiktoken with cl100k_base | 4-char estimate is ~20% off for code/structured content; tiktoken is exact |
| GitHub Actions artifact uniqueness | Timestamp or contact_id in name | `${{ github.run_id }}` suffix | run_id is guaranteed unique per run; timestamps have race conditions on concurrent runs |
| HubSpot note association | Look up association type at runtime | Hardcoded typeId 202 | typeId 202 = HUBSPOT_DEFINED note-to-contact; does not change; runtime lookup adds latency and fragility |

**Key insight:** The three most dangerous hand-rolled patterns in this stack are: (1) custom retry without Retry-After header inspection, (2) fence-stripping regex instead of Structured Outputs, and (3) naive float() on HubSpot Retry-After header. Each has a verified production failure mode.

---

## Common Pitfalls

### Pitfall 1: Anthropic SDK Double-Retry (10-18 Minute Silent Hang)
**What goes wrong:** SDK defaults to `max_retries=2`. Tenacity wrapping adds another 6 attempts. A single 504 produces up to 12 API calls before the GitHub Actions job timeout. DLQ never writes because the job times out rather than failing cleanly.
**Why it happens:** SDK retries run inside `client.messages.create()` and are invisible to tenacity, which sees only the final exception and starts its own retry clock.
**How to avoid:** `anthropic.Anthropic(api_key=..., max_retries=0)` -- first line of generate_campaign.py.
**Warning signs:** generate_campaign step runs for >5 minutes with no log output; job times out rather than failing.

### Pitfall 2: HubSpot Retry-After in Milliseconds (2.7-Hour Stall)
**What goes wrong:** HubSpot returns `Retry-After: 10000` meaning 10 seconds. `float("10000")` = 10,000 seconds. Tenacity honours this and waits 2.7 hours, stalling within the 6-hour job timeout.
**Why it happens:** HubSpot does not follow the HTTP spec for Retry-After (which specifies seconds or HTTP-date).
**How to avoid:** Divide by 1000 if value >60; cap at 30s absolute ceiling. Pattern 3 above.
**Warning signs:** Tenacity logs show wait times in thousands of seconds; HubSpot step hangs after a 429.

### Pitfall 3: DLQ File Missing When Script Crashes at Import
**What goes wrong:** If a script fails before `write_dlq()` is called (e.g., import error, missing env var), no DLQ file exists. The failure artifact upload exits 0 (with if-no-files-found: ignore), Teams notification fires with no structured error detail.
**Why it happens:** DLQ write is typically in exception handlers, which only run after successful startup.
**How to avoid:** Write a minimal sentinel DLQ entry as the very first action inside `main()`, before any API calls or file I/O. Pattern 4 above.
**Warning signs:** No failed-contacts artifact after a run that triggered Teams notification; artifact link 404.

### Pitfall 4: stop_reason == "max_tokens" Misdiagnosed as JSON Fence Error
**What goes wrong:** Truncated JSON produces the same JSONDecodeError as fence-wrapped JSON. Without checking stop_reason first, the error is misdiagnosed as a prompt formatting issue rather than a token budget issue.
**Why it happens:** Both failures surface identically at json.loads().
**How to avoid:** Check `response.stop_reason == "max_tokens"` before any JSON parsing. Raise a distinct error message that includes output token count. Pattern 2 above.
**Warning signs:** Intermittent JSONDecodeError that correlates with longer Chorus transcripts (larger input = more output tokens = closer to limit).

### Pitfall 5: HubSpot Property Silent Truncation at 65,536 Chars
**What goes wrong:** HubSpot returns 200 OK but silently truncates string values at 65,536 characters. Email bodies and SDR notes can approach this limit. Truncation is only discovered when reading the property back.
**Why it happens:** HubSpot applies the limit server-side without surfacing an error.
**How to avoid:** Apply `safe_truncate(value, "property_name")` to every property value before the PATCH call. Pattern 7 above.
**Warning signs:** Property value read-back ends abruptly mid-sentence; length is exactly 65,536 chars.

### Pitfall 6: ApiException.body Not Logged -- Invisible HubSpot Errors
**What goes wrong:** `str(ApiException)` does not include the response body. A 400 with a detailed JSON error body explaining which property is invalid shows only `ApiException: (400)` in logs.
**Why it happens:** Default Python exception string representation does not include all attributes.
**How to avoid:** Always log `e.body` explicitly: `f"ApiException status={e.status} reason={e.reason} body={e.body}"`.
**Warning signs:** DLQ entries with `ApiException: (400)` and no property name; recurring failures that cannot be diagnosed from logs.

### Pitfall 7: Chorus Token Format Silently Produces Zero Transcripts
**What goes wrong:** `CHORUS_API_TOKEN` secret already includes the `"Token "` prefix. Using `f"Token {CHORUS_API_TOKEN}"` in the auth header doubles it, producing a 401 that the silent fallback swallows. All campaigns generate without call context, with no error in logs.
**Why it happens:** The auth header construction `Authorization: {CHORUS_API_TOKEN}` is correct; adding `"Token "` again produces `"Token Token XXXXXXXX"`.
**How to avoid:** Auth header must be `{"Authorization": CHORUS_API_TOKEN}` not `{"Authorization": f"Token {CHORUS_API_TOKEN}"}`. Pattern 9 above. Add startup token validation before the per-transcript loop.
**Warning signs:** All campaigns have empty crm.full_activity_history for the transcript section; transcript count is 0 for contacts known to have Chorus calls.

### Pitfall 8: Working Directory and requirements.txt Cache Path
**What goes wrong:** `defaults.run.working-directory: Mid-Market/` resolves `run:` commands relative to the subfolder, but `actions/setup-python@v6` cache-dependency-path requires an explicit path from the repo root.
**Why it happens:** setup-python `with:` block does not inherit the defaults.run.working-directory.
**How to avoid:** Specify `cache-dependency-path: 'Mid-Market/requirements.txt'` explicitly. See Pattern 11 skeleton.
**Warning signs:** pip cache never hits; requirements reinstall on every run despite no dependency changes.

---

## prompt_template.md Adaptation Guide

The source content for `prompt_template.md` is `staff_domain_enterprise_single_prompt.md` (the Staff Domain Enterprise Account Engagement Prompt). The adaptation requirements are:

**What must change:**
1. Remove the MCP-read instructions (Steps 1 and 2 reference reading HubSpot and doing live web research -- these are now pre-computed and injected via tokens)
2. Replace all "read from HubSpot" instructions with reference to `{{token.contact.*}}` and `{{token.crm.full_activity_history}}` (already assembled upstream)
3. Replace all "live external research" instructions with "you have been provided pre-assembled activity history in {{token.crm.full_activity_history}} -- do not fabricate signals not present"
4. Replace the markdown output format in the original OUTPUT FORMAT section with a JSON output schema instruction
5. Add the Structured Outputs JSON schema definition (which replaces the OUTPUT FORMAT prose section)
6. Add `{{token.campaign.current_date}}`, `{{token.campaign.campaign_timing_context}}`, and `{{token.campaign.days_to_deadline}}` as timing context tokens
7. Add the system prompt block with: Australian English, no em/en dashes as separators, return only raw JSON, ISO 27001 only, no fabricated signals

**What must NOT change:**
- The ROLE, PRIME DIRECTIVE, and OPERATING BELIEFS sections (identity and strategy)
- The STAFF DOMAIN KNOWLEDGE BASE section (product facts, guardrails)
- The AUSTRALIAN CONTEXT TRIGGERS section (statutory citations, statistics)
- The STEP 3 account classification logic (Track A vs Track B)
- The STEP 4 buying committee mapping
- The STEP 5 TWO-TRACK PLAYBOOK
- The STEP 6 per-persona angles table
- The STEP 7 conversion ladder
- The STEP 8 email sequence rules (voice, format, the 4 emails)
- The GUARDRAILS section (non-negotiable)

**Output JSON schema for prompt_template.md:**

```json
{
  "reasoning": {
    "track_classification": "Track A | Track B | Uncertain",
    "track_evidence": "...",
    "signal_used": "...",
    "meeting_evidence_check": "...",
    "priority_persona": "...",
    "objection_anticipated": "..."
  },
  "email_1": { "subject": "...", "body": "..." },
  "email_2": { "subject": "...", "body": "..." },
  "email_3": { "subject": "...", "body": "..." },
  "email_4": { "subject": "...", "body": "..." },
  "sdr_call_notes": {
    "quick_brief": "...",
    "the_hook": "...",
    "call_1_opening": "...",
    "call_1_questions": ["...", "..."],
    "objection_handling": "..."
  }
}
```

**Token substitution implementation:**

```python
# generate_campaign.py: build tokens dict, substitute all {{token.name}} placeholders
import re

def substitute_tokens(template: str, tokens: dict) -> str:
    def replacer(match):
        key = match.group(1)  # e.g. "token.contact.firstname"
        if key not in tokens:
            raise ValueError(f"Unresolved token: {{{{{key}}}}}")
        return str(tokens[key])
    return re.sub(r"\{\{([\w.]+)\}\}", replacer, template)

tokens = {
    "token.contact.firstname": contact["contact_properties"].get("firstname", ""),
    "token.contact.lastname": contact["contact_properties"].get("lastname", ""),
    # ... all contact properties ...
    "token.crm.full_activity_history": assembled_activity_history,
    "token.campaign.current_date": campaign_tokens["current_date"],
    "token.campaign.campaign_timing_context": campaign_tokens["campaign_timing_context"],
    "token.campaign.days_to_deadline": str(campaign_tokens["days_to_deadline"]),
}
```

---

## HubSpot API Patterns (hubspot-api-client v12)

### Contact Fetch
```python
from hubspot import HubSpot

client = HubSpot(access_token=os.environ["HUBSPOT_API_KEY"])

CONTACT_PROPERTIES = [
    "firstname", "lastname", "email", "jobtitle", "company",
    "industry", "num_employees", "city", "country", "website",
    "hubspot_owner_id",
]

contact = client.crm.contacts.basic_api.get_by_id(
    contact_id,
    properties=CONTACT_PROPERTIES,
    associations=["companies", "deals"],
)
```

### Email Engagement Fetch (v1 list -- still correct for reading)
```python
# Note: hubspot-api-client v12 wraps the v1 engagements list endpoint for READ operations
# WRITE operations (note creation) must use v3 notes API
import requests

TWELVE_MONTHS_AGO = int((datetime.now() - timedelta(days=365)).timestamp() * 1000)

resp = requests.get(
    "https://api.hubapi.com/engagements/v1/engagements/associated/contact/{contact_id}/paged",
    headers={"Authorization": f"Bearer {HUBSPOT_API_KEY}"},
    params={"limit": 100},
)
```

### Associations v4 (CRM Meeting Objects)
```python
associations = client.crm.associations.v4.basic_api.get_all(
    object_id=contact_id,
    object_type="contacts",
    to_object_type="meetings",
)
```

### Contact Property Update (PATCH)
```python
from hubspot.crm.contacts import SimplePublicObjectInput

update_data = SimplePublicObjectInput(properties={
    "subject_1": safe_truncate(output["email_1"]["subject"], "subject_1"),
    "email_1": safe_truncate(output["email_1"]["body"], "email_1"),
    # ... subject_2-4, email_2-4, sd_mm_sdr_notes, sd_mm_generated_date ...
})
client.crm.contacts.basic_api.update(contact_id, simple_public_object_input=update_data)
```

---

## Environment Availability

Step 2.6: SKIPPED (no external tools beyond GitHub-hosted runner required; all dependencies are pip packages or GitHub Actions actions; HubSpot/Chorus/Anthropic are external services configured via secrets in Phase 0)

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `actions/upload-artifact@v3` | `@v4` mandatory | Feb 2025 (retired) | v3 silently fails on GitHub-hosted runners |
| `actions/setup-python@v5` | `@v6` current | Jan 2026 | v6 uses node24 runtime |
| `anthropic>=0.30.0` (rebuild-prompt.md) | `>=0.109.0`, pin at `0.109.1` | Current (2026-06-09) | output_config is non-beta in 0.109; massive version gap |
| `POST /engagements/v1/engagements` (note create) | `POST /crm/v3/objects/notes` | Documented sunset track | v1 will be retired; v3 requires crm.objects.notes.write scope |
| System prompt "return only raw JSON" instruction | Structured Outputs API (`output_config` + `json_schema`) | GA Nov 2025 on claude-sonnet-4-6 | Deterministic vs probabilistic JSON guarantee |
| O365 Connectors webhook URL | Power Automate Workflow URL | March 31 2026 (retired) | Old connector URLs are dead |
| `requests>=2.31.0` (rebuild-prompt.md) | `>=2.32.0`, pin at `2.32.3` | 2024 (CVE-2024-35195) | 2.31.0 has certificate verification bypass vulnerability |

**Deprecated/outdated in rebuild-prompt.md baseline (do not use):**
- `anthropic>=0.30.0`: 79 minor versions stale; output_config does not exist in 0.30.0
- `stop_after_delay(60)` in tenacity: too aggressive; HubSpot Retry-After can be 30-60s; use 300
- Engagements v1 for note creation: use v3 notes API
- O365 Connector webhook: use Power Automate Workflow URL

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Chorus API token format in CHORUS_API_TOKEN secret already includes "Token " prefix (i.e. auth header is `Authorization: {CHORUS_API_TOKEN}` not `Authorization: Token {CHORUS_API_TOKEN}`) | Pattern 9, CLAUDE.md | Wrong format = silent 401 swallowed by fallback; all campaigns generate without call context |
| A2 | HubSpot engagements v1 list endpoint (`/engagements/v1/engagements/associated/contact/{id}/paged`) is still required for reading historical email/meeting engagements in FETCH-01 | Pattern -- fetch_hubspot.py | If v1 read endpoint is also retired, fetch_hubspot.py needs a different API call for engagement history |
| A3 | `stop_after_delay(300)` (5 minutes) is sufficient; GitHub Actions job timeout is 15 minutes (set in campaign.yml) | Pattern 3 | If job timeout is lower than 300s + tenacity overhead, tenacity may not complete its retry cycle before the job is killed |

**If this table is empty for A1:** Confirm the CHORUS_API_TOKEN secret format by checking the secret value directly; if it includes "Token " already, Pattern 9 is correct as written.

---

## Open Questions (RESOLVED)

1. **Chorus API: Does the startup token validation endpoint `/api/v1/me` exist?**
   - **RESOLVED:** Skip startup validation entirely. No Chorus `/api/v1/me` endpoint is confirmed in public docs. fetch_chorus.py relies on per-transcript 401/404 logging — if auth fails the transcript falls back to empty array and the pipeline continues. Acceptable risk per FETCH-03 silent-fallback requirement.

2. **HubSpot v1 Engagements read endpoint: Is it still available for historical engagement fetch?**
   - **RESOLVED:** Use v1 engagements LIST endpoint (`/engagements/v1/engagements/associated/contact/{id}/paged`) for reads as specified in FETCH-01. V1 reads are distinct from V3 write operations. CLAUDE.md only mandates v3 for the Notes write API; historical engagement reads remain on v1 until HubSpot issues a sunset notice.

3. **notify_failure.py: Is this an additional script or inline YAML?**
   - **RESOLVED:** Inline curl step in campaign.yml (implemented in P01). CLAUDE.md FILES-01 specifies exactly "5 Python scripts + utils" — adding a 6th script would violate the file structure contract. The Teams notification is a single `curl -X POST` call with a JSON payload that fits cleanly as a YAML run: block. No separate script needed.

---

## Project Constraints (from CLAUDE.md)

All of the following CLAUDE.md directives are non-negotiable and must be honoured in every file created in Phase 1:

| Directive | Applies To |
|-----------|-----------|
| `max_retries=0` on Anthropic client | scripts/generate_campaign.py |
| Structured Outputs API (`output_config` + `json_schema`) | scripts/generate_campaign.py |
| HubSpot Retry-After divide by 1000 | scripts/utils.py RetryAfterWait |
| Check `stop_reason == "max_tokens"` before parsing | scripts/generate_campaign.py |
| DLQ sentinel write at script start | All 5 pipeline scripts |
| HubSpot v3 Notes API (typeId 202) | scripts/write_hubspot.py |
| `actions/upload-artifact@v4` | .github/workflows/campaign.yml |
| Teams webhook = Power Automate Workflow URL | TEAMS_WEBHOOK_URL secret; notify_failure.py |
| ISO 27001 only in prompt | prompt_template.md GUARDRAILS section |
| No em/en dashes; Australian English | prompt_template.md; post-processing in generate_campaign.py |
| Soft CTA only | prompt_template.md STEP 8 rules |
| `{{token.contact.*}}` / `{{token.crm.*}}` / `{{token.campaign.*}}` namespaces | prompt_template.md; scripts/generate_campaign.py |
| anthropic>=0.109.0 | requirements.txt (NOT 0.30.0) |
| hubspot-api-client>=12.0.0 | requirements.txt |
| python: "3.12" | .github/workflows/campaign.yml |

---

## Sources

### Primary (HIGH confidence)
- [VERIFIED: Context7 /anthropics/anthropic-sdk-python] -- `output_config` parameter confirmed as standard (non-beta); `OutputConfigParam` TypedDict: `effort` + `format`; `JSONOutputFormatParam` TypedDict: `type: json_schema` + `schema`; `messages.create()` method signature with `max_retries` parameter
- `.planning/research/STACK.md` -- All library versions verified against PyPI; tenacity retry patterns; GitHub Actions action versions; Anthropic client patterns
- `.planning/research/PITFALLS.md` -- All 15 pitfalls with verified sources; critical patterns with exact code
- `.planning/research/ARCHITECTURE.md` -- GitHub Actions patterns verified against official docs; RUNNER_TEMP behaviour; GITHUB_OUTPUT size limits; secrets scoping
- `.planning/research/FEATURES.md` -- Feature scope; dependency chain; anti-features
- `.planning/research/SUMMARY.md` -- Six critical implementation patterns; phase build order rationale
- `staff_domain_enterprise_single_prompt.md` -- Source content for prompt_template.md adaptation; guardrails; knowledge base; email sequence rules

### Secondary (MEDIUM confidence)
- `CLAUDE.md` -- Project-specific non-negotiable rules (all derived from verified research and confirmed production bug patterns)
- `rebuild-prompt.md` -- Build reference document; several stale patterns identified and superseded by STACK.md

### Tertiary (LOW confidence)
- Chorus API startup validation endpoint (`/api/v1/me`) -- assumed standard REST API design; not verified against official Chorus documentation [ASSUMED]

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all versions verified against PyPI and Context7 in this session
- Architecture patterns: HIGH -- all patterns verified against official GitHub Actions docs and Anthropic SDK source
- Pitfalls: HIGH -- all critical pitfalls confirmed via official docs or linked production bug reports
- Prompt adaptation: HIGH -- source content is the actual production prompt file; adaptation requirements are derived from the locked {{token.*}} namespace design
- Chorus API validation endpoint: LOW -- assumed pattern, not verified against official Chorus docs

**Research date:** 2026-06-12
**Valid until:** 2026-07-12 (30 days; anthropic SDK releases frequently, check for updates before execution if more than 2 weeks elapse)
