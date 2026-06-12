---
plan: "01-P04"
phase: 1
title: "scripts/fetch_chorus.py — Chorus AI Transcript Fetch"
wave: 2
depends_on: ["01-P01", "01-P02"]
autonomous: true
files_modified:
  - Mid-Market/scripts/fetch_chorus.py
requirements: ["FETCH-03"]

must_haves:
  truths:
    - "DLQ sentinel written before any Chorus API call (retry_count=0, error_message='script_started')"
    - "CHORUS_API_TOKEN used directly as Authorization header value (NOT prepended with 'Token ' — token already includes prefix)"
    - "Silent fallback on 404, 401, and timeout — returns empty array, never raises"
    - "Startup token validation against Chorus API to catch bad tokens early (logs 401 explicitly)"
    - "Conversation IDs sourced from hubspot_contact.json chorus_conversation_ids AND INPUT_CHORUS_IDS env var (merged, deduplicated)"
    - "Output written to $RUNNER_TEMP/chorus_transcripts.json as array"
  artifacts:
    - path: "Mid-Market/scripts/fetch_chorus.py"
      provides: "Chorus AI transcript fetcher — step 2 of pipeline"
      contains: "chorus.ai/api/v1/conversations"
  key_links:
    - from: "Mid-Market/scripts/fetch_chorus.py"
      to: "$RUNNER_TEMP/chorus_transcripts.json"
      via: "json.dump to CHORUS_OUTPUT path"
      pattern: "chorus_transcripts.json"
---

<objective>
Create Mid-Market/scripts/fetch_chorus.py, the second pipeline script. It fetches call transcripts from Chorus AI for all conversation IDs found in the HubSpot data. Silent fallback on any failure — the pipeline must continue with empty transcripts if Chorus is unreachable.

Purpose: Enriches the activity history with call transcript content, giving Claude context about previous sales conversations. Complete silent-fallback design means Chorus issues never block campaign generation.

Output: $RUNNER_TEMP/chorus_transcripts.json as an array of transcript objects (empty array if no IDs or all fetches fail).
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P02-SUMMARY.md
</context>

<interfaces>
Upstream input from $RUNNER_TEMP/hubspot_contact.json:
```json
{
  "chorus_conversation_ids": ["abc123", "def456"]
}
```

Chorus API call:
```python
GET https://chorus.ai/api/v1/conversations/{id}?fields=recording.utterances
headers = {"Authorization": os.environ["CHORUS_API_TOKEN"]}
# CRITICAL: CHORUS_API_TOKEN already includes "Token " prefix
# DO NOT use f"Token {CHORUS_API_TOKEN}" — that doubles the prefix
```

Output to $RUNNER_TEMP/chorus_transcripts.json:
```json
[
  {
    "conversation_id": "abc123",
    "utterances": [
      {"speaker": "rep", "text": "Hello...", "start_time": 0}
    ]
  }
]
```
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement fetch_chorus.py with silent fallback</name>
  <files>Mid-Market/scripts/fetch_chorus.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Pattern 9: Chorus Silent Fallback, Pitfall 7: Chorus Token Format, Pattern 4: DLQ Sentinel, Pattern 10: RUNNER_TEMP)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rule 5: DLQ sentinel at script start)
    - Mid-Market/scripts/utils.py (verify write_dlq, RETRY_KWARGS signatures)
  </read_first>
  <behavior>
    - Test 1: merge_and_dedupe_ids(["id1", "id2"], "id2,id3") returns ["id1", "id2", "id3"] (no duplicates)
    - Test 2: merge_and_dedupe_ids([], "") returns []
    - Test 3: fetch_transcript returns None on HTTP 404 (silent — no raise)
    - Test 4: fetch_transcript returns None on HTTP 401 (silent — no raise, but logs warning)
    - Test 5: fetch_transcript returns None on requests.Timeout (silent — no raise)
    - Test 6: fetch_transcript returns transcript dict on HTTP 200
    - Test 7: output JSON is always a list (even when all fetches fail — empty list not null)
  </behavior>
  <action>
    Create Mid-Market/scripts/fetch_chorus.py implementing:

    IMPORTS:
    - json, os, sys
    - import requests
    - from scripts.utils import write_dlq

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - HUBSPOT_OUTPUT = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
    - CHORUS_OUTPUT = os.path.join(RUNNER_TEMP, "chorus_transcripts.json")
    - STEP_NAME = "fetch_chorus"
    - CHORUS_BASE = "https://chorus.ai/api/v1"

    HELPER: validate_chorus_token(token: str) -> None
    - GET https://chorus.ai/api/v1/me with headers={"Authorization": token}, timeout=10
    - if resp.status_code == 401: raise RuntimeError("CHORUS_API_TOKEN invalid -- check secret value; ensure it includes 'Token ' prefix")
    - All other responses (200, 404, connection errors): pass silently (Chorus endpoint may not exist)
    - Wrap in try/except requests.exceptions.RequestException: pass (non-fatal)

    HELPER: fetch_transcript(token: str, conversation_id: str) -> dict | None
    - try:
        resp = requests.get(f"{CHORUS_BASE}/conversations/{conversation_id}?fields=recording.utterances",
                            headers={"Authorization": token}, timeout=30)
        if resp.status_code in (401, 404):
            print(f"WARNING: Chorus {resp.status_code} for {conversation_id} -- skipping", file=sys.stderr)
            return None
        resp.raise_for_status()
        data = resp.json()
        return {"conversation_id": conversation_id, "utterances": data.get("recording", {}).get("utterances", [])}
    - except requests.Timeout:
        print(f"WARNING: Chorus timeout for {conversation_id} -- skipping", file=sys.stderr)
        return None
    - except requests.ConnectionError:
        print(f"WARNING: Chorus connection error for {conversation_id} -- skipping", file=sys.stderr)
        return None
    - DO NOT catch all Exception here — only network errors; let unexpected errors surface

    HELPER: merge_and_dedupe_ids(ids_from_hubspot: list, env_override: str) -> list[str]
    - Start with ids_from_hubspot (list)
    - Parse env_override: [x.strip() for x in env_override.split(",") if x.strip()]
    - Merge and deduplicate preserving order: list(dict.fromkeys(ids_from_hubspot + env_ids))
    - Return deduplicated list

    MAIN LOGIC:
    1. contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
    2. contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    3. SENTINEL: write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0) — BEFORE any logic
    4. CHORUS_API_TOKEN = os.environ["CHORUS_API_TOKEN"]
       (CRITICAL: this value already includes "Token " prefix — use as-is in Authorization header)
    5. Run startup token validation: validate_chorus_token(CHORUS_API_TOKEN)
       - 401 raises RuntimeError (bad token = should fail loudly, not silently)
       - All other errors pass (endpoint might not exist)
    6. Read $RUNNER_TEMP/hubspot_contact.json; extract chorus_conversation_ids list
       - If file not found: use empty list (fetch_chorus always writes output even on empty)
    7. ENV_CHORUS_IDS = os.environ.get("INPUT_CHORUS_IDS", "")
    8. all_ids = merge_and_dedupe_ids(chorus_ids_from_hubspot, ENV_CHORUS_IDS)
    9. transcripts = []
       for conv_id in all_ids:
           result = fetch_transcript(CHORUS_API_TOKEN, conv_id)
           if result is not None:
               transcripts.append(result)
    10. Write transcripts (list) to CHORUS_OUTPUT — always write even if empty
        json.dump(transcripts, f, indent=2)
    11. Print f"Wrote {len(transcripts)}/{len(all_ids)} transcripts to {CHORUS_OUTPUT}"

    EXCEPTION HANDLING:
    - Wrap steps 4-11 in try/except Exception as e
    - On exception: write_dlq(contact_id, contact_email, STEP_NAME, str(e), 0); raise

    NOTE: 401 from startup validation DOES raise (bad token is a hard failure).
    401 per-transcript does NOT raise (silent fallback per FETCH-03).

    if __name__ == "__main__": main()
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "import scripts.fetch_chorus; print('IMPORT OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "import scripts.fetch_chorus" exits 0
    - grep "write_dlq" Mid-Market/scripts/fetch_chorus.py returns a match at TOP of main() before any API calls
    - grep "CHORUS_API_TOKEN" Mid-Market/scripts/fetch_chorus.py returns a match used directly as header value
    - grep -v "Token.*CHORUS_API_TOKEN\|f.Token" Mid-Market/scripts/fetch_chorus.py — no "Token {token}" double-prefix pattern present
    - grep "chorus.ai/api/v1/conversations" Mid-Market/scripts/fetch_chorus.py returns a match
    - grep "401" Mid-Market/scripts/fetch_chorus.py returns a match (silent fallback for per-transcript 401)
    - grep "Timeout" Mid-Market/scripts/fetch_chorus.py returns a match (timeout handling)
    - grep "chorus_transcripts.json" Mid-Market/scripts/fetch_chorus.py returns a match (output path)
    - grep "INPUT_CHORUS_IDS" Mid-Market/scripts/fetch_chorus.py returns a match (env override source)
    - grep "RUNNER_TEMP" Mid-Market/scripts/fetch_chorus.py returns a match
  </acceptance_criteria>
  <done>fetch_chorus.py exists, imports cleanly, writes $RUNNER_TEMP/chorus_transcripts.json. DLQ sentinel first. CHORUS_API_TOKEN used as-is (no "Token " prefix doubling). Silent fallback on 404/401/timeout per transcript. Hard fail on startup 401.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| CHORUS_API_TOKEN -> Authorization header | Secret value passed directly; token format includes "Token " prefix already |
| chorus_transcripts.json | Call transcript content (PII: names, conversation content) written to ephemeral RUNNER_TEMP |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P04-01 | Information Disclosure | Call transcript content in chorus_transcripts.json | accept | RUNNER_TEMP is ephemeral runner storage; destroyed post-job; artifact upload is access-controlled to repo members only |
| T-P04-02 | Tampering | INPUT_CHORUS_IDS env var override | mitigate | IDs are passed to a URL path; sanitised by splitting on comma and stripping whitespace; no shell execution of IDs |
| T-P04-03 | Information Disclosure | CHORUS_API_TOKEN double-prefix bug | mitigate | Explicit check in acceptance criteria; token used directly from env var without prepending "Token "; silent 401 would swallow the error |
| T-P04-04 | Availability | Chorus API unreachable | accept | Entire Chorus fetch fails gracefully with empty transcripts; pipeline continues; SDR receives campaign without transcript context |
</threat_model>

<verification>
After task completes:
1. python3 -c "import scripts.fetch_chorus" — exits 0
2. grep "write_dlq" Mid-Market/scripts/fetch_chorus.py — returns a match
3. grep "chorus.ai/api/v1/conversations" Mid-Market/scripts/fetch_chorus.py — returns a match
4. grep "Timeout" Mid-Market/scripts/fetch_chorus.py — returns a match
5. grep "INPUT_CHORUS_IDS" Mid-Market/scripts/fetch_chorus.py — returns a match
</verification>

<success_criteria>
- fetch_chorus.py imports cleanly
- DLQ sentinel written before any API call
- CHORUS_API_TOKEN used directly (no double "Token " prefix)
- Per-transcript 404/401/timeout are silent (return None, continue loop)
- Startup 401 raises RuntimeError (hard fail)
- Output always written as a list (even empty)
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P04-SUMMARY.md`
</output>
