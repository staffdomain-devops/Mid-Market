# Domain Pitfalls

**Domain:** GitHub Actions AI email campaign pipeline (HubSpot + Chorus AI + Claude API)
**Project:** Staff Domain Mid-Market Enterprise Outreach Automation
**Researched:** 2026-06-12
**Confidence:** HIGH (all critical pitfalls verified against official docs or confirmed real-world bug reports)

---

## Critical Pitfalls

Mistakes that cause silent failures, data loss, billing waste, or full rewrites.

---

### Pitfall 1: Anthropic SDK Double-Retry — Silent 10+ Minute Hangs

**What goes wrong:**
The Anthropic Python SDK ships with `max_retries=2` by default. When you wrap API calls with tenacity, you get two retry layers fighting each other. Each tenacity retry fires a fresh SDK call which may itself retry twice internally. Worst case: a 504 with a ~60s upstream timeout produces `3 SDK retries × 6 tenacity retries × 60s = 18+ minutes of silent hanging` before the job times out.

**Why it happens:**
The SDK's built-in retry is invisible — it runs inside `client.messages.create()` and tenacity only sees the exception *after* the SDK exhausts its own attempts. The outer tenacity layer then treats it as a fresh attempt.

**Consequences:**
- GitHub Actions job hangs silently for the full timeout window (6-hour default)
- No failure notification fires; pipeline appears stuck
- Full billing for all retry attempts even though output is zero
- DLQ never written because the job doesn't fail cleanly — it times out

**Prevention:**
Always pass `max_retries=0` when constructing the Anthropic client. Tenacity is the sole retry controller.

```python
# generate_campaign.py
client = anthropic.Anthropic(
    api_key=os.environ["ANTHROPIC_API_KEY"],
    max_retries=0,  # CRITICAL: tenacity handles all retries — never let the SDK retry
)
```

**Warning signs:**
- `generate_campaign` step runs for >5 minutes without log output
- GitHub Actions job eventually times out rather than failing with an exception
- No DLQ entry written despite the run appearing to fail

**Applies to:** `scripts/generate_campaign.py` — Phase 1 (Claude integration)

**Source:** Confirmed in real-world bug reports: [NousResearch/hermes-agent#26293](https://github.com/NousResearch/hermes-agent/issues/26293), [HKUDS/nanobot#2511](https://github.com/HKUDS/nanobot/issues/2511)

---

### Pitfall 2: HubSpot Engagements v1 API — Active Endpoint on a Sunset Track

**What goes wrong:**
`POST /engagements/v1/engagements` is the "legacy" endpoint and is on a documented sunset track. The v1 Engagements API endpoint was explicitly labelled "legacy" in the HubSpot developer documentation. HubSpot is actively migrating the community toward `/crm/v3/objects/notes`. Building on v1 now means a forced migration rewrite when the endpoint is retired.

**Current state (as of 2026-06-12):**
The endpoint still responds, but HubSpot's new date-based versioning system (`/YYYY-MM/` format, announced March 2026) makes the v1 endpoint a clear migration target. The v3 notes API (`POST /crm/v3/objects/notes`) is the documented replacement and supports HTML in `hs_note_body` with contact association in the same request body.

**v3 replacement pattern:**
```python
# write_hubspot.py — create note using v3 notes API
payload = {
    "properties": {
        "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),  # ms epoch
        "hs_note_body": html_body,   # HTML is accepted
    },
    "associations": [
        {
            "to": {"id": contact_id},
            "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}]
        }
    ]
}
response = requests.post(
    "https://api.hubapi.com/crm/v3/objects/notes",
    headers={"Authorization": f"Bearer {HUBSPOT_API_KEY}", "Content-Type": "application/json"},
    json=payload,
)
```

**Consequences of staying on v1:**
- Hard migration when v1 is sunset (no advance notice pattern — HubSpot has sunset APIs with 90-day notice)
- Different scope requirements: v3 requires `crm.objects.notes.write` scope; v1 used legacy `contacts-rw`

**Warning signs:**
- HubSpot changelog entries tagged "Sunset" or "Deprecated" for Engagements v1
- Increased 4xx responses from the v1 endpoint without code changes

**Applies to:** `scripts/write_hubspot.py` — Phase 1 (HubSpot write-back); address before first production deploy

**Source:** [HubSpot Deprecated APIs](https://developers.hubspot.com/docs/reference/api/deprecated), [HubSpot Community note creation v3](https://community.hubspot.com/t5/APIs-Integrations/Here-s-how-to-create-a-note-on-a-contact-through-the-API/m-p/1064339)

---

### Pitfall 3: Claude JSON Output — Markdown Fence Wrapping Causing Parse Failures

**What goes wrong:**
Claude does not guarantee raw JSON even when the system prompt says "return only raw JSON". The model periodically wraps output in triple-backtick fences (` ```json ... ``` `) or adds a preamble like "Here's your campaign:". `json.loads()` throws `JSONDecodeError` on any of these variants, which causes `generate_campaign.py` to fail and writes a DLQ entry — even though Claude produced correct content.

**Why it happens:**
Instruction-following for formatting is probabilistic. Under token pressure near `max_tokens`, formatting instructions are more likely to be dropped. The fence wrapping is extremely common when the model is asked to produce "structured output" in the system prompt.

**Prevention strategy (two-layer):**

Layer 1 — Structured Outputs API (eliminate the problem entirely):
```python
# generate_campaign.py — use output_config for guaranteed JSON
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=16384,
    output_config={
        "format": {
            "type": "json_schema",
            "schema": CAMPAIGN_OUTPUT_SCHEMA  # define your full schema here
        }
    },
    messages=[{"role": "user", "content": prompt}],
)
# response.content[0].text is guaranteed-valid JSON, no fences, no preamble
```
Structured Outputs is GA on `claude-sonnet-4-6` as of November 2025 with no beta header required.

Layer 2 — Defensive parser fallback (belt-and-suspenders for any prompt that can't use structured outputs):
```python
import re

def extract_json(raw: str) -> dict:
    # Strip markdown fences first
    stripped = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.MULTILINE)
    stripped = re.sub(r"\s*```$", "", stripped.strip(), flags=re.MULTILINE)
    # Try direct parse
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        # Brace extraction fallback: find first { and match to closing }
        start = raw.find("{")
        if start == -1:
            raise ValueError(f"No JSON object found in response: {raw[:200]}")
        # Walk to find matching brace
        depth = 0
        for i, ch in enumerate(raw[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(raw[start:i+1])
        raise ValueError("Unbalanced braces in Claude response")
```

**Warning signs:**
- `json.JSONDecodeError` in `generate_campaign.py` logs
- Log lines showing response starts with ` ``` ` or "Here's" or "Sure,"
- Intermittent failures (not every run) — indicates probabilistic wrapping

**Applies to:** `scripts/generate_campaign.py` — Phase 1 (Claude integration)

**Source:** [Crawl4AI Bug #1663](https://github.com/unclecode/crawl4ai/issues/1663), [Anthropic Structured Outputs docs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

---

### Pitfall 4: max_tokens=16384 Truncating the Campaign JSON Mid-Object

**What goes wrong:**
`claude-sonnet-4-6` has a 64K token output limit. The campaign output (4 emails × ~300 words + SDR call notes) can easily exceed 4,000–8,000 output tokens when combined with the `reasoning` block. If `max_tokens` is too low, Claude stops mid-JSON. The response has `stop_reason: "max_tokens"`, and `generate_campaign.py` tries to `json.loads()` a truncated string, producing a `JSONDecodeError` that looks identical to the fence-wrapping failure above.

**Why it's insidious:**
You're billed for the full call even though the output is unusable. The stop reason is in `response.stop_reason`, not the exception — so without explicit checking, every truncation looks like a JSON parse bug rather than a token budget bug.

**Prevention:**
```python
response = client.messages.create(...)

# ALWAYS check stop_reason before parsing
if response.stop_reason == "max_tokens":
    raise ValueError(
        f"Claude output was truncated at {response.usage.output_tokens} tokens. "
        f"Increase max_tokens or reduce prompt size. "
        f"Partial output: {response.content[0].text[:500]}"
    )
```

Set `max_tokens` conservatively higher than your expected output. The campaign schema with reasoning should comfortably fit in 16,384 tokens, but if the `reasoning` block is verbose or transcripts are long, bump to 32,768. Do not set it to the model maximum (64K) as this increases per-request cost ceiling.

**Warning signs:**
- `stop_reason` is `"max_tokens"` instead of `"end_turn"` in logs
- JSON parse failures that correlate with large input payloads (long Chorus transcripts)
- Email bodies being generated as empty or cut off after `email_3`

**Applies to:** `scripts/generate_campaign.py` — Phase 1 (Claude integration)

**Source:** [Anthropic models overview](https://platform.claude.com/docs/en/about-claude/models/overview), confirmed max output 64K for claude-sonnet-4-6

---

### Pitfall 5: GitHub Actions Artifact Upload Failing Silently When DLQ File Doesn't Exist

**What goes wrong:**
The failure workflow step copies `$RUNNER_TEMP/failed_contacts.json` and uploads it as an artifact. But this step only runs when a *previous script step* fails. If the script failed before it had a chance to call `write_dlq()` (e.g., at import time, or before the contact_id was read from env), the file doesn't exist. `actions/upload-artifact` with the default `if-no-files-found: warn` silently succeeds with a warning, so the artifact is never uploaded and the Teams webhook has no DLQ reference — the failure is effectively invisible.

**The compound failure scenario:**
1. `fetch_hubspot.py` crashes on startup (bad import, missing secret)
2. No DLQ file is written to `$RUNNER_TEMP`
3. Failure step runs, finds no file, emits a log warning, exits 0
4. Teams notification fires but the artifact link is dead
5. Re-running the workflow starts fresh with no context on what failed

**Prevention:**
```yaml
# .github/workflows/campaign.yml — failure artifact step
- name: Upload failed contact DLQ
  if: failure()
  uses: actions/upload-artifact@v4
  with:
    name: failed-contacts-${{ github.run_id }}
    path: ${{ runner.temp }}/failed_contacts.json
    if-no-files-found: ignore   # Don't fail the failure handler itself
    retention-days: 30          # Longer retention for DLQ than success artifacts

- name: Notify Teams on failure
  if: failure()
  run: |
    # Read DLQ if it exists, otherwise use generic message
    if [ -f "$RUNNER_TEMP/failed_contacts.json" ]; then
      DLQ_MSG=$(python -c "import json,sys; d=json.load(open('$RUNNER_TEMP/failed_contacts.json')); print(d.get('error_message','unknown')[:200])" 2>/dev/null || echo "DLQ unreadable")
    else
      DLQ_MSG="Script failed before DLQ could be written (check run logs)"
    fi
```

Also: write a minimal DLQ entry as the *very first thing* in each script, then update it on error:
```python
# Early sentinel write at top of main()
write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0)
# ... rest of script
# On exception, overwrite with actual error
```

**Warning signs:**
- Artifact "failed-contacts" not appearing after a run that triggered the failure notification
- Teams message saying "DLQ unreadable" or artifact link returning 404

**Applies to:** `.github/workflows/campaign.yml` — Phase 1 (orchestration)

---

## Moderate Pitfalls

Mistakes that cause incorrect behaviour or operational friction without catastrophic failure.

---

### Pitfall 6: HubSpot Rate Limit — Retry-After Header in Milliseconds, Not Seconds

**What goes wrong:**
HubSpot's 429 response includes a `Retry-After` header, but the value is in **milliseconds**, not seconds as the HTTP spec defines. The tenacity `RetryAfterWait` pattern (which calls `float(retry_after)`) will interpret a value like `"10000"` as 10,000 seconds (2.7 hours) rather than 10 seconds, causing the job to stall out against the GitHub Actions 6-hour timeout.

**Current rate limits (confirmed as of 2026-06-12):**
- Professional/Enterprise private apps: 190 calls per 10 seconds (not 10/second as commonly cited)
- Daily limits: 625K (Professional) / 1M (Enterprise)

**Prevention:**
```python
class RetryAfterWait:
    def __call__(self, retry_state):
        exc = retry_state.outcome.exception()
        if exc and hasattr(exc, 'response') and exc.response is not None:
            retry_after_raw = exc.response.headers.get('Retry-After')
            if retry_after_raw:
                retry_after_s = float(retry_after_raw)
                # HubSpot Retry-After is in milliseconds — convert if value > 60
                # (no legitimate Retry-After in seconds exceeds 60 for a burst limit)
                if retry_after_s > 60:
                    retry_after_s = retry_after_s / 1000
                return min(retry_after_s, 30)  # cap at 30s to prevent stall
        return 0  # fall through to exponential backoff
```

**Warning signs:**
- Tenacity logs show wait times of thousands of seconds
- GitHub Actions job hangs on a 429 retry for the HubSpot step

**Applies to:** All scripts using HubSpot SDK or HubSpot requests calls — Phase 1

**Source:** [HubSpot rate limits docs](https://developers.hubspot.com/docs/developer-tooling/platform/usage-guidelines), [HubSpot community rate limit thread](https://community.hubspot.com/t5/APIs-Integrations/Rate-limits-API/m-p/1002704)

---

### Pitfall 7: Tenacity Retry Predicate — HubSpot ApiException vs requests HTTPError Have Different Attribute Paths

**What goes wrong:**
`hubspot-api-client` throws `ApiException` (from `hubspot.exceptions`), while raw `requests` calls throw `requests.exceptions.HTTPError`. Both need different attribute paths to extract the HTTP status code. A single predicate function that checks `e.status` will miss HTTPErrors (which use `e.response.status_code`), and one that checks `e.response.status_code` will throw `AttributeError` on an `ApiException`. The result: the retry predicate silently falls through and either retries everything (including hard 4xx) or retries nothing.

**Why it matters for this project specifically:**
`fetch_hubspot.py` uses both the `hubspot-api-client` SDK (which raises `ApiException`) and raw `requests` calls for the Engagements API. `write_hubspot.py` does the same. A single `_is_retryable(e)` predicate must handle both.

**Prevention:**
```python
# utils/retry.py — shared across all scripts
from hubspot.exceptions import ApiException
from requests.exceptions import HTTPError

def _is_retryable(exc: Exception) -> bool:
    """Return True only for transient errors (429, 5xx). Never retry permanent 4xx."""
    # HubSpot SDK raises ApiException with .status attribute
    if isinstance(exc, ApiException):
        return exc.status == 429 or exc.status >= 500

    # requests raises HTTPError; status is on .response
    if isinstance(exc, HTTPError):
        if exc.response is None:
            return True  # network-level error, worth retrying
        code = exc.response.status_code
        return code == 429 or code >= 500

    # Connection/timeout errors from requests are always retryable
    if isinstance(exc, (requests.exceptions.ConnectionError,
                        requests.exceptions.Timeout)):
        return True

    # Anthropic SDK raises anthropic.APIStatusError with .status_code
    try:
        import anthropic
        if isinstance(exc, anthropic.APIStatusError):
            return exc.status_code == 429 or exc.status_code >= 500
    except ImportError:
        pass

    return False  # all other exceptions: fail fast
```

**Warning signs:**
- Tenacity retrying on 404 (contact not found) — runaway retry loop for permanent errors
- `AttributeError: 'ApiException' object has no attribute 'response'` in logs
- Tenacity never retrying even when HubSpot returns 503

**Applies to:** All four scripts — Phase 1; create a shared `scripts/utils.py` to avoid duplication

---

### Pitfall 8: Chorus AI 401 Silent Fallback — Wrong Token Format Masked as "No Transcripts"

**What goes wrong:**
The Chorus API uses `Authorization: Token XXXXXXXX` format (not `Bearer`). If the token format is wrong, Chorus returns a 401. The design spec calls for "silent fallback on 401" — the script swallows the error and continues with empty transcripts. This means a misconfigured `CHORUS_API_TOKEN` secret will silently produce campaigns with no call context, with no error visible in the run logs unless you explicitly log the 401.

**The secondary variant:**
Chorus also returns 401 for transcripts where the authenticated user doesn't have access to the conversation (e.g., conversations owned by a deleted user or a different org unit). This is indistinguishable from an auth failure at the response level.

**Prevention:**
```python
# fetch_chorus.py — distinguish auth failures from access denials

def fetch_transcript(conversation_id: str) -> dict | None:
    resp = requests.get(
        f"https://chorus.ai/api/v1/conversations/{conversation_id}?fields=recording.utterances",
        headers={"Authorization": f"Token {CHORUS_API_TOKEN}"},
        timeout=30,
    )
    if resp.status_code == 401:
        # Log the 401 explicitly — do NOT silently swallow it
        print(f"WARNING: Chorus 401 for conversation {conversation_id}. "
              f"Check CHORUS_API_TOKEN format (must be 'Token XXXX', not 'Bearer XXXX') "
              f"and token permissions.", file=sys.stderr)
        return None  # silent fallback continues, but operator is informed
    if resp.status_code == 404:
        print(f"INFO: Chorus 404 for {conversation_id} — conversation may be deleted", file=sys.stderr)
        return None
    resp.raise_for_status()
    return resp.json()
```

Add a startup validation call to confirm the token is valid before the per-transcript loop:
```python
def validate_chorus_token():
    """Fail fast if token format is wrong — before we silently discard all transcripts."""
    resp = requests.get(
        "https://chorus.ai/api/v1/me",
        headers={"Authorization": f"Token {CHORUS_API_TOKEN}"},
        timeout=10,
    )
    if resp.status_code == 401:
        raise RuntimeError(
            "CHORUS_API_TOKEN is invalid or incorrectly formatted. "
            "Expected format: 'Token XXXXXXXX' (not Bearer)."
        )
```

**Warning signs:**
- All campaigns generated with empty `crm.full_activity_history` for the call transcript section
- Chorus step exits 0 but transcript count is 0 for contacts known to have calls
- No 4xx logged in Chorus step output

**Applies to:** `scripts/fetch_chorus.py` — Phase 1 (Chorus integration)

---

### Pitfall 9: HubSpot Property Value Truncated at 65,536 Characters — No API Error Returned

**What goes wrong:**
HubSpot silently truncates string values written to `single-line text` and `multi-line text` properties at 65,536 characters. The API returns 200 OK. You only discover the truncation when reading the property back. For this project: the `email_1`–`email_7` bodies are multi-line text properties. A campaign with long email bodies plus heavy formatting could approach the limit. The `sd_mm_sdr_notes` property is the highest risk — the SDR notes block can be several thousand words.

**Prevention:**
```python
# write_hubspot.py — enforce truncation before write, not after
HUBSPOT_TEXT_LIMIT = 65_000  # 65,536 is the hard limit; use 65,000 for safety margin

def safe_truncate(value: str, prop_name: str) -> str:
    if len(value) > HUBSPOT_TEXT_LIMIT:
        print(f"WARNING: Property '{prop_name}' exceeds {HUBSPOT_TEXT_LIMIT} chars "
              f"({len(value)} chars). Truncating.", file=sys.stderr)
        return value[:HUBSPOT_TEXT_LIMIT - 3] + "..."
    return value

# Apply before every property update
properties = {
    "email_1": safe_truncate(output["email_1"]["body"], "email_1"),
    "sd_mm_sdr_notes": safe_truncate(sdr_notes_text, "sd_mm_sdr_notes"),
    # ...
}
```

**Warning signs:**
- HubSpot contact record shows email body ending abruptly mid-sentence
- Property value read-back length is exactly 65,536 chars
- No error in write_hubspot.py logs despite visible truncation

**Applies to:** `scripts/write_hubspot.py` — Phase 1 (HubSpot write-back)

**Source:** [HubSpot property field types](https://knowledge.hubspot.com/properties/property-field-types-in-hubspot)

---

### Pitfall 10: RUNNER_TEMP File Paths — Cleaned Between Runs, Not Between Steps

**What goes wrong:**
`RUNNER_TEMP` is cleaned at the start/end of each *job*, not each step. This is the intended behaviour for this project (inter-step file passing). However, two common mistakes arise:

**Mistake A — Assuming files persist across workflow re-runs:**
If a step fails and the workflow is re-run, `RUNNER_TEMP` is a fresh directory. `fetch_hubspot.py` must be the first step, not skipped. If only `generate_campaign.py` is re-run (e.g., using GitHub Actions step skipping hacks), it will try to read `hubspot_contact.json` from `RUNNER_TEMP` and get a `FileNotFoundError`.

**Mistake B — RUNNER_TEMP is not the workspace directory:**
Scripts that write files using relative paths (e.g., `open("output.json", "w")`) write to the GitHub workspace (`GITHUB_WORKSPACE`), not `RUNNER_TEMP`. These files persist in the repository checkout directory and are visible to `actions/upload-artifact` with a relative path, but they are NOT cleaned up between runs on self-hosted runners. On GitHub-hosted runners this is harmless but on any future self-hosted setup it causes file accumulation.

**Prevention:**
Always construct all intermediate file paths from `RUNNER_TEMP`:
```python
import os

RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")  # /tmp fallback for local dev

HUBSPOT_OUTPUT = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
CHORUS_OUTPUT = os.path.join(RUNNER_TEMP, "chorus_transcripts.json")
TOKENS_OUTPUT = os.path.join(RUNNER_TEMP, "campaign_tokens.json")
CAMPAIGN_OUTPUT = os.path.join(RUNNER_TEMP, "campaign_output.json")
DLQ_PATH = os.path.join(RUNNER_TEMP, "failed_contacts.json")
```

Never use bare filenames. Never use `./` relative paths for intermediate data.

**Warning signs:**
- `FileNotFoundError: hubspot_contact.json` in `generate_campaign.py` logs
- Step works locally but fails in Actions (local dev uses `.` for RUNNER_TEMP fallback that happens to have the file from a previous run)

**Applies to:** All four scripts and the YAML — Phase 1

---

### Pitfall 11: Make.com Fires workflow_dispatch — GitHub Actions Concurrent Run Collision

**What goes wrong:**
Make.com fires a `workflow_dispatch` event for each contact added to the HubSpot list. If multiple contacts are added in rapid succession (bulk list import scenario), GitHub Actions queues multiple concurrent runs. By default, all runs execute in parallel. This is fine for compute, but creates a race condition if any step writes to a shared path — which doesn't happen with the `RUNNER_TEMP` design (each run gets an isolated temp dir). The real risk is GitHub's concurrent job limits per account:

- Free: 20 concurrent jobs
- Pro: 40 concurrent jobs
- Enterprise: 500 concurrent jobs

A bulk import of 50 contacts will queue 50 `campaign.yml` runs. On a Free/Pro account, runs beyond the concurrency limit queue silently and may delay execution by hours — and Make.com has no awareness of this delay.

**Secondary risk:** Make.com will retry the GitHub API `workflow_dispatch` call if it receives a non-2xx response. GitHub returns 422 if the `ref` branch doesn't exist, which Make.com treats as a retriable error, causing duplicate workflow triggers.

**Prevention:**
Add a concurrency group with `cancel-in-progress: false` to queue rather than cancel:
```yaml
# .github/workflows/campaign.yml
concurrency:
  group: campaign-${{ github.event.inputs.contact_id }}
  cancel-in-progress: false  # queue, do not cancel — each contact must complete
```

This uses the contact_id as the concurrency key, so duplicate triggers for the same contact cancel the pending duplicate (good), while different contacts run in parallel (also good).

For bulk imports: set Make.com's HubSpot list-watch scenario to have a rate limit of 1 contact per 30 seconds if you are on a Free/Pro GitHub account.

**Warning signs:**
- Multiple identical `campaign.yml` runs for the same `contact_id` in the Actions tab
- Long queue times during batch imports with no failure messages

**Applies to:** `.github/workflows/campaign.yml` and Make.com configuration — Phase 1

---

### Pitfall 12: HubSpot SDK ApiException Swallowing Response Body — Error Messages Invisible

**What goes wrong:**
When `hubspot-api-client` raises `ApiException`, the exception `str()` representation sometimes does not include the full response body — particularly for validation errors (400) where HubSpot returns a detailed JSON error body explaining which property is invalid. Without logging `e.body` explicitly, the DLQ only captures `"ApiException: (400)"` with no context.

**Prevention:**
```python
from hubspot.exceptions import ApiException

try:
    client.crm.contacts.basic_api.update(contact_id, properties=props)
except ApiException as e:
    error_detail = f"ApiException status={e.status} reason={e.reason} body={e.body}"
    write_dlq(contact_id, contact_email, "write_hubspot", error_detail, attempt_count)
    raise
```

Always log `e.body` for ApiException, not just `str(e)`.

**Warning signs:**
- DLQ entries with `"ApiException: (400)"` and no property name or validation message
- Recurring failures on specific contacts that can't be diagnosed from logs

**Applies to:** `scripts/fetch_hubspot.py` and `scripts/write_hubspot.py` — Phase 1

---

## Minor Pitfalls

Nuisances that waste time during development but don't cause production failures.

---

### Pitfall 13: HubSpot Batch Property Update vs Individual — Not Required for This Use Case

**What goes wrong (non-issue for this project, common trap):**
The HubSpot batch contact update API (`POST /crm/v3/objects/contacts/batch/update`) allows updating up to 100 contacts in a single call. Many developers reflexively reach for batch APIs. For this pipeline, you're always updating a *single contact per run*, so individual update (`PATCH /crm/v3/objects/contacts/{id}`) is the correct and simpler choice. Using batch for a single record adds unnecessary payload complexity and a different error model (batch API returns 207 Multi-Status — you must check each individual result for errors, not just the top-level HTTP status code).

**Prevention:** Use `client.crm.contacts.basic_api.update(contact_id, ...)` for the per-contact update in `write_hubspot.py`. Reserve batch API knowledge for future bulk backfill scenarios.

**Applies to:** `scripts/write_hubspot.py`

---

### Pitfall 14: GitHub Actions env Var for JSON Payload — 48KB Limit Still Applies

**What goes wrong:**
Although the architecture correctly uses `RUNNER_TEMP` JSON files for inter-step data (avoiding the env var limit), it's tempting to pass small summaries or debug info via `echo "DATA=..." >> $GITHUB_ENV`. GitHub Actions enforces a ~48KB limit per individual environment variable. A contact object with full email history can easily exceed this. The silently truncated value causes downstream steps to receive malformed JSON.

**Prevention:** Never pass structured data (dicts, lists, any JSON) via `GITHUB_ENV`. The `RUNNER_TEMP` file pattern is the correct approach for all inter-step data. Only pass scalar values (contact_id, step name, boolean flags) via environment variables.

```yaml
# WRONG: passing JSON through env
- run: echo "CONTACT_DATA=$(cat $RUNNER_TEMP/hubspot_contact.json)" >> $GITHUB_ENV

# RIGHT: read file directly in next step
- run: python scripts/generate_campaign.py
  env:
    RUNNER_TEMP: ${{ runner.temp }}
    # Scripts read JSON files from RUNNER_TEMP directly, not env vars
```

**Applies to:** `.github/workflows/campaign.yml` — throughout

---

### Pitfall 15: HubSpot Private App Scope Misconfiguration — Engagements vs Notes

**What goes wrong:**
The HubSpot Private App requires explicit scopes. The v1 engagements API and the v3 notes API use different scope requirements:
- v1 Engagements: required `contacts-rw` (legacy scope)
- v3 Notes: requires `crm.objects.notes.write` and `crm.objects.notes.read` (granular scopes)

Additionally, fetching email engagements and meeting engagements in `fetch_hubspot.py` requires `crm.objects.emails.read` and `crm.objects.meetings.read` — these are separate from `crm.objects.contacts.read`. Missing granular scopes return 403 with a body like `"You do not have the required scopes: crm.objects.emails.read"`, but only at runtime.

**Minimum required scopes for this project:**
```
crm.objects.contacts.read
crm.objects.contacts.write
crm.objects.owners.read
crm.objects.emails.read
crm.objects.meetings.read
crm.objects.notes.read
crm.objects.notes.write
```

**Warning signs:**
- 403 errors with scope error messages in the first run
- `fetch_hubspot.py` successfully reads contact properties but returns empty email/meeting history
- `write_hubspot.py` creates properties but note creation returns 403

**Applies to:** HubSpot Private App setup — Phase 0 (pre-build configuration)

---

## Phase-Specific Warnings

| Phase/Script | Likely Pitfall | Mitigation |
|--------------|----------------|------------|
| `generate_campaign.py` (Phase 1) | Double-retry hang from SDK + tenacity | Pass `max_retries=0` to Anthropic client on first line |
| `generate_campaign.py` (Phase 1) | JSON parse failure from markdown fences | Use Structured Outputs API with `output_config` |
| `generate_campaign.py` (Phase 1) | Silent truncation at max_tokens | Check `stop_reason == "max_tokens"` before json.loads |
| `write_hubspot.py` (Phase 1) | Engagements v1 sunset risk | Build against v3 notes API from day one |
| `write_hubspot.py` (Phase 1) | Property values silently truncated | Apply 65,000 char limit before write |
| `fetch_chorus.py` (Phase 1) | 401 swallowed, zero transcripts silently | Add startup token validation + explicit 401 log |
| All scripts (Phase 1) | Wrong exception type in retry predicate | Separate `ApiException` and `HTTPError` paths in `_is_retryable` |
| All scripts (Phase 1) | RUNNER_TEMP path assumption | Use `os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), filename)` |
| `campaign.yml` (Phase 1) | DLQ upload fails when file doesn't exist | Set `if-no-files-found: ignore` on DLQ artifact upload step |
| `campaign.yml` (Phase 1) | Retry-After in ms causes hour-long wait | Cap Retry-After at 30s; divide by 1000 if >60 |
| HubSpot setup (Phase 0) | Missing granular scopes for emails/meetings/notes | Create Private App with full scope list before first test run |
| Make.com setup (Phase 0) | Duplicate triggers for same contact | Use `concurrency.group: campaign-${{ github.event.inputs.contact_id }}` |

---

## Sources

- [Anthropic SDK double-retry bug report (NousResearch)](https://github.com/NousResearch/hermes-agent/issues/26293)
- [Anthropic SDK double-retry bug report (nanobot)](https://github.com/HKUDS/nanobot/issues/2511)
- [Anthropic Structured Outputs documentation](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [Anthropic Models Overview — claude-sonnet-4-6 max output 64K](https://platform.claude.com/docs/en/about-claude/models/overview)
- [HubSpot API Usage Guidelines — rate limits 190/10s](https://developers.hubspot.com/docs/developer-tooling/platform/usage-guidelines)
- [HubSpot Deprecated/Sunsetted APIs](https://developers.hubspot.com/docs/reference/api/deprecated)
- [HubSpot Notes v3 API guide](https://developers.hubspot.com/docs/api-reference/crm-notes-v3/guide)
- [HubSpot Property Field Types — 65,536 char limit](https://knowledge.hubspot.com/properties/property-field-types-in-hubspot)
- [HubSpot error handling — Retry-After](https://developers.hubspot.com/docs/api-reference/error-handling)
- [Claude JSON markdown fence bug (crawl4ai)](https://github.com/unclecode/crawl4ai/issues/1663)
- [Tenacity documentation](https://tenacity.readthedocs.io/en/stable/)
- [GitHub Actions upload-artifact — if-no-files-found](https://github.com/actions/upload-artifact)
- [GitHub Actions concurrency docs](https://docs.github.com/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs)
- [Make.com webhook rate limits](https://hookdeck.com/webhooks/platforms/how-to-solve-make-com-webhook-rate-limit-errors)
