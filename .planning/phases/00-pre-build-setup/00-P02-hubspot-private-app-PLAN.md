---
plan: "00-P02"
phase: 0
title: "HubSpot Private App Creation"
wave: 1
depends_on: []
autonomous: false
files_modified: []
requirements: ["SETUP-03"]

must_haves:
  truths:
    - "HubSpot Private App exists with exactly the 7 required CRM scopes and no extras"
    - "Private App token can authenticate a contact read API call and return 200"
    - "Token is copied and available to configure HUBSPOT_API_KEY secret in Plan P01"
  artifacts:
    - path: "HubSpot Settings > Private Apps > Staff Domain Mid-Market Automation (remote)"
      provides: "API token with CRM read/write scopes for all Phase 1 scripts"
  key_links:
    - from: "fetch_hubspot.py"
      to: "HubSpot CRM API"
      via: "HUBSPOT_API_KEY secret injected as Bearer token"
      pattern: "GET /crm/v3/objects/contacts/{id}?properties=... returns 200"
    - from: "write_hubspot.py"
      to: "HubSpot CRM API"
      via: "HUBSPOT_API_KEY secret"
      pattern: "PATCH /crm/v3/objects/contacts/{id} and POST /crm/v3/objects/notes return 200/201"
---

<objective>
Create a HubSpot Private App with exactly the 7 scopes required by Phase 1 scripts, copy the generated token, and verify it authenticates successfully against the HubSpot API.

Purpose: All five Phase 1 scripts that interact with HubSpot (fetch_hubspot.py, write_hubspot.py) use this token. Missing scopes return silent 403 responses that are misdiagnosed as code bugs. Over-permissioned apps violate least-privilege.

Output: HubSpot Private App token with exactly 7 scopes, verified via API call.
</objective>

<execution_context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\REQUIREMENTS.md
</execution_context>

<context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\ROADMAP.md
@C:\Users\irahfo\Outreach\Mid Market\CLAUDE.md
</context>

<tasks>

<task type="checkpoint:human-action">
  <name>Task 1: Create HubSpot Private App with exactly 7 CRM scopes</name>

  <read_first>
    REQUIREMENTS.md section SETUP-03 — the exact list of 7 scopes (copy this list verbatim).
    CLAUDE.md section "Secrets Required" — HUBSPOT_API_KEY description.
    CLAUDE.md section "Critical Implementation Rules" rule 6 — confirms write_hubspot.py uses v3 Notes API which requires crm.objects.notes.write scope.
  </read_first>

  <action>
  Step 1 — Navigate to Private Apps:
  - Log in to HubSpot as a Super Admin for the Staff Domain portal
  - Navigate to: Settings (gear icon) > Integrations > Private Apps
  - Click "Create a private app"

  Step 2 — Basic info tab:
  - App name: Staff Domain Mid-Market Automation
  - Description: GitHub Actions pipeline for enterprise outreach campaign generation. Reads contacts, writes email/subject properties and notes. Used by staffdomain-devops/Mid-Market.
  - Logo: optional, skip

  Step 3 — Scopes tab — add EXACTLY these 7 scopes, no more:

  Under "CRM":
    crm.objects.contacts.read     — fetch_hubspot.py reads contact properties
    crm.objects.contacts.write    — write_hubspot.py updates subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date
    crm.objects.notes.read        — fetch_hubspot.py reads existing notes
    crm.objects.notes.write       — write_hubspot.py creates campaign note via v3 Notes API
    crm.objects.deals.read        — fetch_hubspot.py reads deal stage
    crm.owners.read               — fetch_hubspot.py reads owner first names
    crm.objects.companies.read    — fetch_hubspot.py reads company properties

  DO NOT add any other scopes. Do not add:
    - crm.objects.deals.write (not needed)
    - crm.lists.read or crm.lists.write (Make.com uses its own HubSpot connection, not this token)
    - Any marketing, CMS, or settings scopes
    - Any OAuth scopes

  Step 4 — Review and create:
  - Click "Create app" → review the scope list one final time
  - On the confirmation dialog, click "Continue creating"

  Step 5 — Copy the token:
  - The token is displayed immediately after creation (shown once in full, then masked)
  - Token format: starts with "pat-na1-" or similar regional prefix
  - COPY the full token and save to 1Password or team password manager immediately
  - This token becomes the value for HUBSPOT_API_KEY in GitHub Actions secrets (Plan P01, Task 2)
  </action>

  <verify>
    <automated>
    Replace HUBSPOT_TOKEN with the copied token and replace TEST_CONTACT_ID with any real HubSpot contact numeric ID from the Staff Domain portal:

    curl -s -o /dev/null -w "%{http_code}" \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      "https://api.hubapi.com/crm/v3/objects/contacts/TEST_CONTACT_ID?properties=firstname,lastname,email"

    Expected: 200

    If 401: token is invalid or was not copied correctly
    If 403: a required scope is missing — return to Private App settings and verify all 7 scopes are ticked
    If 404: contact ID does not exist — use a different contact ID from the portal
    </automated>
  </verify>

  <acceptance_criteria>
    - Private App named "Staff Domain Mid-Market Automation" appears in HubSpot Settings > Private Apps
    - The app's scopes list shows exactly these 7 entries and no others:
        crm.objects.contacts.read
        crm.objects.contacts.write
        crm.objects.notes.read
        crm.objects.notes.write
        crm.objects.deals.read
        crm.owners.read
        crm.objects.companies.read
    - curl GET /crm/v3/objects/contacts/{id}?properties=firstname returns 200 with the token
    - Token has been saved to team password manager (not just in a browser tab)
    - HUBSPOT_API_KEY secret in GitHub Actions (from Plan P01) has been updated with this token value if it was previously set to a placeholder
  </acceptance_criteria>

  <done>HubSpot Private App created with exactly 7 scopes. Token verified via 200 API response. Token stored securely and loaded into HUBSPOT_API_KEY GitHub Actions secret.</done>
</task>

<task type="checkpoint:human-action">
  <name>Task 2: Verify write scopes — patch a contact property and confirm notes write access</name>

  <read_first>
    REQUIREMENTS.md section SETUP-03 — confirms crm.objects.contacts.write and crm.objects.notes.write are required.
    REQUIREMENTS.md section WRITE-01 — describes what write_hubspot.py writes to contacts (subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date).
    REQUIREMENTS.md section WRITE-02 — confirms v3 Notes API POST /crm/v3/objects/notes with association typeId 202.
    CLAUDE.md Critical Implementation Rules rule 6 — HubSpot v3 Notes API, NOT v1 Engagements.
  </read_first>

  <action>
  Use the Private App token to verify both write scopes are functional before Phase 1 code is written. This prevents discovering scope issues during Phase 1 execution.

  Step 1 — Test crm.objects.contacts.write:
  Use a test contact ID (any real contact in the portal — avoid a live SDR-managed contact if possible):

    curl -s -w "\nHTTP_STATUS:%{http_code}" \
      -X PATCH \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"properties": {"sd_mm_sdr_notes": "Phase 0 write-scope verification test"}}' \
      "https://api.hubapi.com/crm/v3/objects/contacts/TEST_CONTACT_ID"

  Note: sd_mm_sdr_notes must already exist as a custom property (created in Plan P03). If Plan P03 has not run yet, substitute an existing standard property like "jobtitle" with value "Phase 0 test" instead.

  Expected: HTTP 200 with the contact object in response body.

  Step 2 — Test crm.objects.notes.write:
  Create a test note on the same contact using v3 Notes API:

    curl -s -w "\nHTTP_STATUS:%{http_code}" \
      -X POST \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "properties": {
          "hs_note_body": "Phase 0 notes write-scope verification test",
          "hs_timestamp": "'"$(date -u +%s000)"'"
        },
        "associations": [
          {
            "to": {"id": "TEST_CONTACT_ID"},
            "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}]
          }
        ]
      }' \
      "https://api.hubapi.com/crm/v3/objects/notes"

  Expected: HTTP 201 with note ID in response body (e.g., {"id": "12345678", ...})

  If 403 on the notes POST: crm.objects.notes.write scope is missing — edit the Private App and re-add it.
  </action>

  <verify>
    <automated>
    Both curl commands above, run in sequence. Record the HTTP status codes from each.

    Contact PATCH: expected 200
    Notes POST: expected 201
    </automated>
  </verify>

  <acceptance_criteria>
    - PATCH /crm/v3/objects/contacts/{id} returns 200 (contacts write scope confirmed)
    - POST /crm/v3/objects/notes returns 201 with a note ID (notes write scope confirmed, v3 API confirmed working)
    - The POST used association typeId 202 (not typeId 1 or any other value) — confirm by re-reading the curl command used
    - A note titled "Phase 0 notes write-scope verification test" is visible on the test contact's timeline in HubSpot UI
  </acceptance_criteria>

  <done>Both write scopes (contacts.write, notes.write) confirmed functional via live API calls. v3 Notes API with association typeId 202 confirmed working.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| HubSpot Private App token to CRM API | Token grants full read/write on contacts, notes, deals, companies, owners within the portal |
| GitHub Actions secret store to scripts | Token injected at runtime as HUBSPOT_API_KEY env var |
| Terminal/local machine to HubSpot API | Token transmitted in Authorization header over HTTPS |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-00-P02-01 | Information Disclosure | HubSpot Private App token | mitigate | Store only in GitHub Actions secret (encrypted at rest) and team password manager; never commit to repo; never log in workflow steps |
| T-00-P02-02 | Elevation of Privilege | Over-permissioned app scopes | mitigate | Restrict to exactly 7 scopes listed in SETUP-03; do not add crm.lists.write or marketing scopes; document scope rationale per scope |
| T-00-P02-03 | Tampering | Contact property writes | mitigate | write_hubspot.py only patches specific known property names (subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date); no dynamic property names from user input |
| T-00-P02-04 | Spoofing | Token leakage via HubSpot UI | accept | HubSpot masks the token in the Private App UI after initial display; low residual risk; monitor HubSpot audit log for unusual API calls |
  | T-00-P02-05 | Denial of Service | HubSpot API rate limits | mitigate | Phase 1 ERR-03 applies tenacity retry with Retry-After header (in milliseconds, divide by 1000); single-contact dispatch reduces burst risk |
</threat_model>

<verification>
After both tasks complete:
1. HubSpot Private App "Staff Domain Mid-Market Automation" has exactly 7 scopes in Settings > Private Apps
2. GET /crm/v3/objects/contacts/{id} returns 200 with the token
3. PATCH /crm/v3/objects/contacts/{id} returns 200 with the token
4. POST /crm/v3/objects/notes (with association typeId 202) returns 201 with the token
5. Token is loaded as HUBSPOT_API_KEY in GitHub Actions secrets
</verification>

<success_criteria>
- HubSpot Private App exists with exactly 7 scopes (not 6, not 8)
- Token authenticates read and write API calls returning 200/201
- v3 Notes API write confirmed working with association typeId 202
- Token is stored in HUBSPOT_API_KEY GitHub Actions secret
</success_criteria>

<output>
After completion, create `.planning/phases/00-pre-build-setup/00-P02-SUMMARY.md` with:
- HubSpot portal ID where the Private App was created
- Private App name and creation date
- Confirmation of all 7 scopes
- API verification results (HTTP status codes from curl tests)
- Confirmation that HUBSPOT_API_KEY GitHub secret was updated
</output>
