---
plan: "01-P08"
phase: 1
title: "scripts/write_hubspot.py — HubSpot CRM Write-Back"
wave: 5
depends_on: ["01-P07"]
autonomous: true
files_modified:
  - Mid-Market/scripts/write_hubspot.py
requirements: ["WRITE-01", "WRITE-02"]

must_haves:
  truths:
    - "DLQ sentinel written before any HubSpot API call (retry_count=0, error_message='script_started')"
    - "Contact properties patched: subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date"
    - "safe_truncate applied to every email body and sdr_notes before PATCH (HubSpot silent 65K truncation)"
    - "HubSpot note created via POST /crm/v3/objects/notes with association typeId 202 (NOT v1 engagements)"
    - "Note creation failure is non-fatal (logs warning, does not raise, does not fail the step)"
    - "sd_mm_generated_date written as YYYY-MM-DD string"
  artifacts:
    - path: "Mid-Market/scripts/write_hubspot.py"
      provides: "HubSpot CRM write-back — final pipeline step"
      contains: "crm/v3/objects/notes"
  key_links:
    - from: "Mid-Market/scripts/write_hubspot.py"
      to: "HubSpot crm/v3/objects/notes"
      via: "requests.post with typeId 202"
      pattern: "typeId.*202\|202.*typeId"
---

<objective>
Create Mid-Market/scripts/write_hubspot.py, the fifth and final pipeline script. It reads campaign_output.json and writes the generated content back to HubSpot: PATCH contact properties (subject_1-4, email_1-4, sdr_notes, generated_date) and POST a new HTML note via the v3 Notes API with association typeId 202.

Purpose: Delivers the AI-generated campaign to HubSpot where SDRs can access it. Note creation is non-fatal — a note API failure should never fail the whole pipeline run.

Output: Updated HubSpot contact record with 4 email subjects, 4 email bodies, SDR notes, generated date, and a new HTML timeline note.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P02-SUMMARY.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P07-SUMMARY.md
</context>

<interfaces>
Input from $RUNNER_TEMP/campaign_output.json:
```python
{
  "email_1": {"subject": str, "body": str},
  "email_2": {"subject": str, "body": str},
  "email_3": {"subject": str, "body": str},
  "email_4": {"subject": str, "body": str},
  "sdr_call_notes": {
    "quick_brief": str,
    "the_hook": str,
    "call_1_opening": str,
    "call_1_questions": [str],
    "objection_handling": str
  },
  "reasoning": dict
}
```

HubSpot v3 Notes API (RESEARCH.md Pattern 5 — CLAUDE.md rule 6):
```python
POST https://api.hubapi.com/crm/v3/objects/notes
{
  "properties": {
    "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
    "hs_note_body": html_body
  },
  "associations": [{
    "to": {"id": contact_id},
    "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}]
  }]
}
```

HubSpot contact PATCH (hubspot-api-client v12):
```python
from hubspot.crm.contacts import SimplePublicObjectInput
client.crm.contacts.basic_api.update(contact_id, simple_public_object_input=update_data)
```
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement write_hubspot.py with contact PATCH and v3 note creation</name>
  <files>Mid-Market/scripts/write_hubspot.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Pattern 5: HubSpot v3 Notes API, HubSpot API Patterns: Contact Property Update PATCH, Pitfall 5: HubSpot Property Silent Truncation, Pitfall 6: ApiException.body not logged)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rule 5: DLQ sentinel, rule 6: v3 Notes API typeId 202)
    - Mid-Market/scripts/utils.py (write_dlq, safe_truncate, RETRY_KWARGS signatures)
  </read_first>
  <behavior>
    - Test 1: build_note_html returns a string containing "<html>" and the quick_brief value
    - Test 2: build_note_html includes all 4 email subjects in the output
    - Test 3: build_properties_dict returns dict with keys subject_1, subject_2, subject_3, subject_4, email_1, email_2, email_3, email_4, sd_mm_sdr_notes, sd_mm_generated_date
    - Test 4: build_properties_dict applies safe_truncate to email body values (values longer than 65000 chars are truncated)
    - Test 5: sd_mm_generated_date value is in YYYY-MM-DD format
  </behavior>
  <action>
    Create Mid-Market/scripts/write_hubspot.py implementing:

    IMPORTS:
    - json, os, sys
    - from datetime import date, datetime, timezone
    - import requests
    - from tenacity import retry
    - from hubspot import HubSpot
    - from hubspot.crm.contacts import SimplePublicObjectInput
    - from hubspot.exceptions import ApiException
    - from scripts.utils import write_dlq, RETRY_KWARGS, safe_truncate

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - CAMPAIGN_INPUT = os.path.join(RUNNER_TEMP, "campaign_output.json")
    - STEP_NAME = "write_hubspot"
    - HUBSPOT_NOTES_URL = "https://api.hubapi.com/crm/v3/objects/notes"

    HELPER: build_note_html(output: dict) -> str
    - Build an HTML string containing:
      - <h3>Staff Domain Mid-Market Campaign Brief</h3>
      - Account context from reasoning dict (track classification, signal used, priority persona)
      - <h4>Email Subjects</h4> with subject_1 through subject_4 as a numbered list
      - <h4>SDR Quick Brief</h4> with sdr_call_notes.quick_brief
      - <h4>The Hook (Cold Call Opening)</h4> with sdr_call_notes.the_hook
      - <h4>Call Preparation</h4> with call_1_opening, call_1_questions, objection_handling
    - Return the complete HTML string

    HELPER: build_properties_dict(output: dict, today_str: str) -> dict
    - Returns dict with these keys (all strings):
      "subject_1": output["email_1"]["subject"],  (no truncation — subject lines are short)
      "subject_2": output["email_2"]["subject"],
      "subject_3": output["email_3"]["subject"],
      "subject_4": output["email_4"]["subject"],
      "email_1": safe_truncate(output["email_1"]["body"], "email_1"),
      "email_2": safe_truncate(output["email_2"]["body"], "email_2"),
      "email_3": safe_truncate(output["email_3"]["body"], "email_3"),
      "email_4": safe_truncate(output["email_4"]["body"], "email_4"),
      "sd_mm_sdr_notes": safe_truncate(format_sdr_notes_plain(output["sdr_call_notes"]), "sd_mm_sdr_notes"),
      "sd_mm_generated_date": today_str,  # YYYY-MM-DD format

    HELPER: format_sdr_notes_plain(sdr_call_notes: dict) -> str
    - Returns plain text representation of sdr_call_notes:
      f"QUICK BRIEF\n{quick_brief}\n\nTHE HOOK\n{the_hook}\n\nOPENING\n{call_1_opening}\n\nQUESTIONS\n{chr(10).join(call_1_questions)}\n\nOBJECTION HANDLING\n{objection_handling}"

    @retry(**RETRY_KWARGS) decorated function: patch_contact(client, contact_id: str, properties: dict) -> None
    - update_data = SimplePublicObjectInput(properties=properties)
    - client.crm.contacts.basic_api.update(contact_id, simple_public_object_input=update_data)
    - On ApiException: log f"ApiException status={e.status} reason={e.reason} body={e.body}" then re-raise
      (RESEARCH.md Pitfall 6 — e.body must be logged for diagnostics)

    NON-RETRIED function: create_note(hubspot_api_key: str, contact_id: str, html_body: str) -> None
    - NOTE: this function is NOT decorated with @retry — note failure is non-fatal
    - payload = {
        "properties": {
          "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
          "hs_note_body": html_body
        },
        "associations": [{
          "to": {"id": contact_id},
          "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}]
        }]
      }
    - resp = requests.post(HUBSPOT_NOTES_URL,
                           headers={"Authorization": f"Bearer {hubspot_api_key}", "Content-Type": "application/json"},
                           json=payload, timeout=30)
    - if not resp.ok:
        print(f"WARNING: Note creation failed {resp.status_code}: {resp.text[:200]}", file=sys.stderr)
        return  # NON-FATAL — do not raise
    - print(f"Note created successfully: {resp.json().get('id', 'unknown')}")

    MAIN LOGIC:
    1. contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
    2. contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    3. SENTINEL: write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0) — BEFORE any file reads or API calls
    4. HUBSPOT_API_KEY = os.environ["HUBSPOT_API_KEY"]
    5. client = HubSpot(access_token=HUBSPOT_API_KEY)
    6. output = json.load(open(CAMPAIGN_INPUT))
    7. today_str = date.today().isoformat()
    8. properties = build_properties_dict(output, today_str)
    9. patch_contact(client, contact_id, properties) — retried via RETRY_KWARGS
    10. print(f"Patched {len(properties)} contact properties for contact {contact_id}")
    11. note_html = build_note_html(output)
    12. create_note(HUBSPOT_API_KEY, contact_id, note_html) — non-fatal if fails
    13. print("Write-back complete")

    EXCEPTION HANDLING:
    - Wrap steps 4-13 in try/except Exception as e
    - On exception from patch_contact (fatal): write_dlq(contact_id, contact_email, STEP_NAME, str(e), 0); raise
    - Note: create_note exceptions are handled internally (non-fatal); they do NOT propagate to outer handler

    if __name__ == "__main__": main()
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "import scripts.write_hubspot; print('IMPORT OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "import scripts.write_hubspot" exits 0
    - grep "write_dlq" Mid-Market/scripts/write_hubspot.py returns a match at TOP of main() before API calls
    - grep "crm/v3/objects/notes" Mid-Market/scripts/write_hubspot.py returns a match (v3 Notes API — CLAUDE.md rule 6)
    - grep "typeId.*202\|associationTypeId.*202" Mid-Market/scripts/write_hubspot.py returns a match (typeId 202 — CLAUDE.md rule 6)
    - grep -v "engagements/v1" Mid-Market/scripts/write_hubspot.py returns the whole file (v1 engagements endpoint NOT used for note creation)
    - grep "safe_truncate" Mid-Market/scripts/write_hubspot.py returns a match (truncation applied before PATCH)
    - grep "sd_mm_sdr_notes\|sd_mm_generated_date" Mid-Market/scripts/write_hubspot.py returns matches (property names match CLAUDE.md)
    - grep "RETRY_KWARGS" Mid-Market/scripts/write_hubspot.py returns a match (patch_contact decorated with retry)
    - grep "WARNING.*Note creation failed\|non-fatal\|not resp.ok" Mid-Market/scripts/write_hubspot.py returns a match (note failure is non-fatal)
    - grep "e.body" Mid-Market/scripts/write_hubspot.py returns a match (ApiException body logged — Pitfall 6)
    - grep "RUNNER_TEMP" Mid-Market/scripts/write_hubspot.py returns a match
    - grep "hs_timestamp" Mid-Market/scripts/write_hubspot.py returns a match
    - grep "SimplePublicObjectInput" Mid-Market/scripts/write_hubspot.py returns a match
  </acceptance_criteria>
  <done>write_hubspot.py exists, imports cleanly, PATCHes 10 contact properties with safe_truncate applied, creates HTML note via v3 Notes API with typeId 202 (non-fatal on failure), DLQ sentinel written first.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| campaign_output.json -> HubSpot contact properties | AI-generated content written to CRM; could contain unexpected characters or very long strings |
| HubSpot Notes API -> contact timeline | HTML content written to HubSpot timeline visible to all portal users with contact access |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P08-01 | Tampering | AI-generated HTML in hs_note_body | mitigate | HTML is generated by Claude under strict system prompt guardrails; content is limited to campaign brief structure; no user-supplied HTML input |
| T-P08-02 | Information Disclosure | contact_id in HubSpot API path | mitigate | contact_id validated as numeric in campaign.yml Validate inputs step before this script runs |
| T-P08-03 | Availability | HubSpot property write fails silently (65K truncation) | mitigate | safe_truncate applied to all email bodies and sdr_notes before PATCH; truncation logged to stderr |
| T-P08-04 | Availability | Note creation failure fails the whole step | mitigate | create_note catches all exceptions internally and logs warning; never re-raises; property PATCH is the critical write |
| T-P08-05 | Information Disclosure | ApiException body logged | accept | Logs contain HubSpot error details (property names, validation messages); accessible only to repo members via Actions log |
</threat_model>

<verification>
After task completes:
1. python3 -c "import scripts.write_hubspot" — exits 0
2. grep "crm/v3/objects/notes" Mid-Market/scripts/write_hubspot.py — returns a match
3. grep "associationTypeId.*202" Mid-Market/scripts/write_hubspot.py — returns a match
4. grep "safe_truncate" Mid-Market/scripts/write_hubspot.py — returns a match
5. grep "sd_mm_sdr_notes" Mid-Market/scripts/write_hubspot.py — returns a match
6. grep "write_dlq" Mid-Market/scripts/write_hubspot.py — returns a match
</verification>

<success_criteria>
- write_hubspot.py imports cleanly
- DLQ sentinel written before any API call
- Contact PATCH writes subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date
- safe_truncate applied to all email bodies and sdr_notes
- Note created via POST crm/v3/objects/notes with typeId 202
- Note failure non-fatal (logs warning, does not raise)
- v1 engagements endpoint NOT used for note creation
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P08-SUMMARY.md`
</output>
