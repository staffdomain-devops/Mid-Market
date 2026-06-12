---
plan: "01-P03"
phase: 1
title: "scripts/fetch_hubspot.py — HubSpot CRM Data Fetch"
wave: 2
depends_on: ["01-P01", "01-P02"]
autonomous: true
files_modified:
  - Mid-Market/scripts/fetch_hubspot.py
requirements: ["FETCH-01", "FETCH-02"]

must_haves:
  truths:
    - "DLQ sentinel written before any HubSpot API call (retry_count=0, error_message='script_started')"
    - "Contact properties fetched: firstname, lastname, email, jobtitle, company, industry, num_employees, city, country, website, hubspot_owner_id"
    - "Email engagements from past 12 months fetched via v1 paged endpoint with HTML stripped by beautifulsoup4"
    - "Meeting engagements from past 12 months fetched including notes, internal_notes, attendees"
    - "CRM meeting objects fetched via v4 associations API"
    - "Chorus conversation IDs extracted via regex r'chorus\\.ai/meeting/(\\w+)' from meeting notes"
    - "Owner first name resolved from hubspot_owner_id"
    - "Output written to $RUNNER_TEMP/hubspot_contact.json with correct schema"
  artifacts:
    - path: "Mid-Market/scripts/fetch_hubspot.py"
      provides: "HubSpot CRM data fetcher — step 1 of pipeline"
      contains: "chorus.ai/meeting"
  key_links:
    - from: "Mid-Market/scripts/fetch_hubspot.py"
      to: "$RUNNER_TEMP/hubspot_contact.json"
      via: "json.dump to HUBSPOT_OUTPUT path"
      pattern: "hubspot_contact.json"
---

<objective>
Create Mid-Market/scripts/fetch_hubspot.py, the first pipeline script. It fetches all CRM context for a contact (properties, email history, meeting history, CRM meeting objects, deal stage, owner name) and writes a structured JSON output to $RUNNER_TEMP/hubspot_contact.json for downstream consumption.

Purpose: Assembles the raw CRM data that generate_campaign.py will use to build the activity history string. This script must be robust — all HubSpot calls are retried via RETRY_KWARGS from utils.py.

Output: $RUNNER_TEMP/hubspot_contact.json with schema: {contact_properties, deal_stage, email_history, meeting_engagements, chorus_conversation_ids, owner_firstname}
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
Upstream utils.py exports:
```python
from scripts.utils import write_dlq, _is_retryable, RETRY_KWARGS, safe_truncate
# RETRY_KWARGS: dict with retry, wait, stop, reraise keys — spread into @retry decorator
# write_dlq(contact_id, contact_email, failed_step, error_message, retry_count)
```

Output schema written to $RUNNER_TEMP/hubspot_contact.json:
```json
{
  "contact_properties": {
    "firstname": "Jane",
    "lastname": "Smith",
    "email": "jane@example.com",
    "jobtitle": "CFO",
    "company": "Acme Corp",
    "industry": "Financial Services",
    "num_employees": "2500",
    "city": "Sydney",
    "country": "Australia",
    "website": "https://acme.com",
    "hubspot_owner_id": "12345",
    "hubspot_owner_firstname": "Sarah"
  },
  "deal_stage": "appointmentscheduled",
  "email_history": [
    {"date": "2025-11-01", "direction": "OUTGOING", "body": "Hi Jane..."}
  ],
  "meeting_engagements": [
    {"date": "2025-12-15", "title": "Discovery call", "notes": "...", "internal_notes": "...", "attendees": ["jane@example.com"]}
  ],
  "chorus_conversation_ids": ["abc123", "def456"]
}
```
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement fetch_hubspot.py</name>
  <files>Mid-Market/scripts/fetch_hubspot.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (HubSpot API Patterns section: Contact Fetch, Email Engagement Fetch, Associations v4, Pattern 4: DLQ Sentinel, Pattern 10: RUNNER_TEMP file paths)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rule 5: DLQ sentinel at script start)
    - Mid-Market/scripts/utils.py (verify write_dlq, RETRY_KWARGS signatures before implementing)
  </read_first>
  <behavior>
    - Test 1: extract_chorus_ids("Call notes from chorus.ai/meeting/abc123def") returns ["abc123def"]
    - Test 2: extract_chorus_ids("No links here") returns []
    - Test 3: extract_chorus_ids("chorus.ai/meeting/id1 and chorus.ai/meeting/id2") returns ["id1", "id2"]
    - Test 4: strip_html("<p>Hello <b>World</b></p>") returns "Hello World" (no HTML tags)
    - Test 5: Output JSON schema contains keys: contact_properties, deal_stage, email_history, meeting_engagements, chorus_conversation_ids
    - Test 6: contact_properties contains hubspot_owner_firstname (resolved from hubspot_owner_id, not raw ID)
  </behavior>
  <action>
    Create Mid-Market/scripts/fetch_hubspot.py implementing:

    IMPORTS:
    - json, os, re, sys
    - from datetime import datetime, timedelta, timezone
    - from bs4 import BeautifulSoup
    - from tenacity import retry
    - from hubspot import HubSpot
    - from hubspot.exceptions import ApiException
    - from scripts.utils import write_dlq, RETRY_KWARGS, safe_truncate

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - HUBSPOT_OUTPUT = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
    - STEP_NAME = "fetch_hubspot"
    - CONTACT_PROPERTIES = ["firstname", "lastname", "email", "jobtitle", "company", "industry", "num_employees", "city", "country", "website", "hubspot_owner_id"]
    - TWELVE_MONTHS_MS = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    - CHORUS_ID_REGEX = re.compile(r'chorus\.ai/meeting/(\w+)')

    SENTINEL PATTERN (CLAUDE.md rule 5 — MUST be first thing in main() before any API calls):
    contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
    contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0)

    HELPER: strip_html(html: str) -> str
    - Use BeautifulSoup(html, "html.parser").get_text(separator=" ").strip()
    - Handle None input: return ""

    HELPER: extract_chorus_ids(text: str) -> list[str]
    - Apply CHORUS_ID_REGEX.findall(text)
    - Return deduplicated list (preserve order, use dict.fromkeys)

    @retry(**RETRY_KWARGS) decorated functions:
    1. fetch_contact(client, contact_id) -> contact object
       - client.crm.contacts.basic_api.get_by_id(contact_id, properties=CONTACT_PROPERTIES, associations=["companies", "deals"])
       - Log ApiException with e.body per RESEARCH.md Pitfall 6: f"ApiException status={e.status} reason={e.reason} body={e.body}"

    2. fetch_engagements(hubspot_api_key, contact_id) -> list of engagement dicts
       - GET https://api.hubapi.com/engagements/v1/engagements/associated/contact/{contact_id}/paged
       - headers: {"Authorization": f"Bearer {hubspot_api_key}"}
       - params: {"limit": 100}
       - Handle pagination: while response has "hasMore", fetch next page with "offset"
       - Filter: only engagements with engagement.createdAt > TWELVE_MONTHS_MS
       - Returns raw engagement list

    3. fetch_deal_stage(client, contact_id) -> str
       - Get associated deals via client.crm.associations.v4.basic_api.get_all(contact_id, "contacts", "deals")
       - If deals found, get first deal properties: client.crm.deals.basic_api.get_by_id(deal_id, properties=["dealstage"])
       - Return deal stage string or "no_deal"

    4. fetch_owner_firstname(client, owner_id) -> str
       - client.crm.owners.owners_api.get_by_id(owner_id)
       - Return owner.first_name or ""
       - Return "" on ApiException (owner lookup is non-critical)

    5. fetch_crm_meetings(client, contact_id) -> list of meeting dicts
       - client.crm.associations.v4.basic_api.get_all(contact_id, "contacts", "meetings")
       - For each meeting ID, fetch meeting properties: client.crm.objects.meetings.basic_api.get_by_id(meeting_id, properties=["hs_meeting_title", "hs_meeting_body", "hs_internal_meeting_notes", "hs_attendee_owner_ids", "hs_timestamp"])
       - Return list of dicts with title, notes, internal_notes, attendees, date

    MAIN LOGIC:
    1. Write sentinel (done above)
    2. Init client = HubSpot(access_token=os.environ["HUBSPOT_API_KEY"])
    3. Fetch contact (call fetch_contact)
    4. Extract contact_properties dict from contact.properties (all CONTACT_PROPERTIES)
    5. Resolve owner: if hubspot_owner_id not empty, call fetch_owner_firstname; add as "hubspot_owner_firstname" key to contact_properties
    6. Fetch engagements list
    7. Process engagements into email_history and meeting_engagements:
       - email_history: type == "EMAIL" -> {date: ISO, direction: INCOMING/OUTGOING, body: strip_html(body_html)}
       - meeting_engagements: type == "MEETING" -> {date: ISO, title: title, notes: notes, internal_notes: internal_notes, attendees: attendees_list}
    8. Extract chorus IDs: apply extract_chorus_ids to all meeting notes and internal notes concatenated
    9. Fetch CRM meetings, add their notes to meeting_engagements list
    10. Build output dict with schema: {contact_properties, deal_stage, email_history, meeting_engagements, chorus_conversation_ids}
    11. Write to HUBSPOT_OUTPUT with json.dump(output, f, indent=2)
    12. Print f"Wrote {len(email_history)} emails, {len(meeting_engagements)} meetings, {len(chorus_ids)} chorus IDs to {HUBSPOT_OUTPUT}"

    EXCEPTION HANDLING:
    - Wrap main logic in try/except Exception as e
    - On exception: write_dlq(contact_id, contact_email, STEP_NAME, str(e), 0); raise

    if __name__ == "__main__": main()
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "import scripts.fetch_hubspot; print('IMPORT OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "import scripts.fetch_hubspot" exits 0 (imports cleanly without runtime errors)
    - grep "write_dlq" Mid-Market/scripts/fetch_hubspot.py returns a match at the TOP of main() before any API calls
    - grep "chorus\.ai/meeting" Mid-Market/scripts/fetch_hubspot.py returns a match (regex present)
    - grep "BeautifulSoup" Mid-Market/scripts/fetch_hubspot.py returns a match (HTML stripping present)
    - grep "hubspot_contact.json" Mid-Market/scripts/fetch_hubspot.py returns a match (output path)
    - grep "RUNNER_TEMP" Mid-Market/scripts/fetch_hubspot.py returns a match
    - grep "RETRY_KWARGS" Mid-Market/scripts/fetch_hubspot.py returns a match (retry applied to API calls)
    - grep "hubspot_owner_firstname" Mid-Market/scripts/fetch_hubspot.py returns a match (owner resolution present)
    - grep "e.body" Mid-Market/scripts/fetch_hubspot.py returns a match (ApiException body logging present)
    - grep "engagements/v1/engagements/associated/contact" Mid-Market/scripts/fetch_hubspot.py returns a match (v1 read endpoint for historical engagements)
  </acceptance_criteria>
  <done>fetch_hubspot.py exists, imports cleanly, writes $RUNNER_TEMP/hubspot_contact.json with contact properties, email history (HTML stripped), meeting engagements, and Chorus conversation IDs. DLQ sentinel written first. Retries via RETRY_KWARGS.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| HubSpot API -> local JSON file | CRM data including contact PII written to RUNNER_TEMP filesystem |
| INPUT_CONTACT_ID (env) -> HubSpot API calls | Contact ID from workflow dispatch is used as API path parameter |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P03-01 | Information Disclosure | hubspot_contact.json contents | accept | RUNNER_TEMP is ephemeral GitHub Actions runner storage; destroyed after job; artifact upload is controlled; low residual risk |
| T-P03-02 | Tampering | INPUT_CONTACT_ID used in API path | mitigate | contact_id is validated as numeric-only in campaign.yml Validate inputs step (Plan P01) before this script runs; integer cast provides additional type safety |
| T-P03-03 | Information Disclosure | ApiException body logged to stderr | mitigate | Logs go to GitHub Actions log (accessible only to repo members); error_message truncated at 2000 chars in write_dlq |
| T-P03-04 | Denial of Service | Unbounded engagement pagination | mitigate | Limit 100 per page; 12-month filter caps total records; tenacity stop_after_delay(300) provides absolute ceiling |
</threat_model>

<verification>
After task completes:
1. python3 -c "import scripts.fetch_hubspot" — exits 0
2. grep "write_dlq" Mid-Market/scripts/fetch_hubspot.py — returns a match
3. grep "chorus\.ai/meeting" Mid-Market/scripts/fetch_hubspot.py — returns a match
4. grep "BeautifulSoup" Mid-Market/scripts/fetch_hubspot.py — returns a match
5. grep "RETRY_KWARGS" Mid-Market/scripts/fetch_hubspot.py — returns a match
</verification>

<success_criteria>
- fetch_hubspot.py imports cleanly
- DLQ sentinel written before any API call
- Chorus ID regex extracts conversation IDs from meeting notes
- HTML stripped from email bodies via beautifulsoup4
- Owner first name resolved and added to contact_properties
- Output JSON written to $RUNNER_TEMP/hubspot_contact.json
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P03-SUMMARY.md`
</output>
