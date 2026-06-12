---
plan: "00-P04"
phase: 0
title: "Make.com Trigger Scenario and End-to-End Verification"
wave: 3
depends_on: ["00-P01", "00-P02", "00-P03"]
autonomous: false
files_modified: []
requirements: ["TRIGGER-01"]

must_haves:
  truths:
    - "Make.com scenario watches the designated HubSpot list for new contacts"
    - "Scenario fires workflow_dispatch to GitHub Actions campaign.yml with contact_id and contact_email inputs"
    - "PAT used by Make.com has actions:write scope confirmed"
    - "Dispatch payload documented and matches the expected GitHub Actions inputs schema"
    - "End-to-end Phase 0 verification: all 4 ROADMAP success criteria confirmed"
  artifacts:
    - path: "Make.com scenario (remote — not version controlled per REQUIREMENTS.md Out of Scope)"
      provides: "Automated trigger that converts HubSpot list additions into GitHub Actions workflow dispatches"
  key_links:
    - from: "HubSpot list (new contact added)"
      to: "Make.com HubSpot Watch List module"
      via: "HubSpot connection in Make.com using a separate HubSpot OAuth connection"
      pattern: "Module polls list at configured interval; triggers on new list member"
    - from: "Make.com HTTP module"
      to: "GitHub Actions API"
      via: "POST https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches"
      pattern: "202 or 204 response = dispatch accepted"
    - from: "GitHub Actions workflow inputs"
      to: "Phase 1 scripts"
      via: "contact_id and contact_email injected as INPUT_CONTACT_ID and INPUT_CONTACT_EMAIL env vars"
      pattern: "Both inputs non-empty = TRIGGER-02 gate passes"
---

<objective>
Build and activate a Make.com scenario that watches a designated HubSpot list and dispatches a GitHub Actions workflow_dispatch event with contact_id and contact_email when a new contact is added. Then perform end-to-end Phase 0 verification confirming all four ROADMAP Phase 0 success criteria are met.

Purpose: This is the live trigger for the entire pipeline. Without it, Phase 1 code runs only via manual curl; with it, SDR actions (adding to HubSpot list) automatically generate campaigns. Make.com configuration is not version-controlled per project scope, so documentation in SUMMARY.md is the only persistent record.

Output: Make.com scenario active, payload documented, Phase 0 success criteria all confirmed.
</objective>

<execution_context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\REQUIREMENTS.md
</execution_context>

<context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\ROADMAP.md
@C:\Users\irahfo\Outreach\Mid Market\CLAUDE.md
@C:\Users\irahfo\Outreach\Mid Market\.planning\STATE.md
</context>

<tasks>

<task type="checkpoint:human-action">
  <name>Task 1: Build and activate the Make.com HubSpot-to-GitHub-Actions scenario</name>

  <read_first>
    REQUIREMENTS.md section TRIGGER-01 — exact API endpoint, payload fields (contact_id as HubSpot numeric ID, contact_email), and PAT scope requirement (actions:write).
    CLAUDE.md section "Architecture" — Make.com is the entry point of the pipeline; workflow_dispatch is the trigger mechanism.
    STATE.md "Blockers/Concerns" — PAT scope must be actions:write (not just repo:read); O365 Connectors retired March 2026 (relevant context for the Teams step in Phase 1, not Make.com itself).
    Plan 00-P01 SUMMARY.md — the PAT created in Task 2 is the one to use here. Confirm its expiry date.
  </read_first>

  <action>
  Log in to Make.com (https://www.make.com) with the Staff Domain account.

  Step 1 — Create a new scenario:
  - Click "+ Create a new scenario"
  - Name the scenario: "Staff Domain Mid-Market — HubSpot to GitHub Dispatch"

  Step 2 — Add Module 1: HubSpot CRM — Watch List Memberships (or Watch Contacts in List)
  - Search for "HubSpot CRM"
  - Select trigger: "Watch Contacts in a List" (or equivalent — the module that fires when a new contact is added to a static or active list)
  - Connect to Staff Domain's HubSpot portal using Make.com's OAuth HubSpot connection (this is a separate connection from the Private App token)
  - Select or create the HubSpot list to watch:
      List name: "Mid-Market Outreach Queue" (create this list in HubSpot first if it does not exist)
      List type: Static list (recommended for manual SDR additions)
  - Configure the module to output at minimum:
      - Contact ID (the numeric HubSpot ID — typically available as {{1.id}} or {{1.vid}})
      - Email (the contact's email address — typically {{1.properties.email}})
  - Set polling interval: every 15 minutes (or the minimum allowed on your Make.com plan)

  Step 3 — Create the HubSpot "Mid-Market Outreach Queue" list (if it does not exist):
  - Open HubSpot in a separate tab
  - Navigate to: Contacts > Lists > Create list
  - List type: Static list
  - Name: Mid-Market Outreach Queue
  - Save the list (leave it empty for now)
  - Return to Make.com and select this list in Module 1

  Step 4 — Add Module 2: HTTP — Make a Request
  - Add an HTTP module after Module 1
  - Configure as follows:

      URL:
        https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches

      Method: POST

      Headers (add each as a separate header):
        Authorization: Bearer PASTE_PAT_HERE
          (Use the Fine-grained PAT created in Plan P01 Task 2 — the one with actions:write scope on staffdomain-devops/Mid-Market)
        Accept: application/vnd.github+json
        X-GitHub-Api-Version: 2022-11-28
        Content-Type: application/json

      Body type: Raw
      Content type: JSON (application/json)

      Body (map the Make.com variables from Module 1):
        {
          "ref": "main",
          "inputs": {
            "contact_id": "{{1.id}}",
            "contact_email": "{{1.properties.email}}"
          }
        }

      Replace {{1.id}} and {{1.properties.email}} with the actual Make.com variable references from Module 1 — the exact variable names depend on which HubSpot module is used. Verify by clicking on the field and selecting from the Module 1 output panel.

      IMPORTANT — contact_id must be the HubSpot numeric ID (integer as string), NOT the email address. It is the value that fetch_hubspot.py passes to GET /crm/v3/objects/contacts/{contact_id}.

  Step 5 — Set error handling on Module 2:
  - Click the module > Add error handler > Ignore (for now — Phase 1 adds retry logic at the script level)

  Step 6 — Save and activate:
  - Click the disk icon to save the scenario
  - Toggle the scenario ON (active)

  Step 7 — Document the scenario for SUMMARY.md:
  Record the following values for the SUMMARY.md (Make.com is not version-controlled):
    - Scenario ID (shown in the URL: make.com/scenarios/{id}/edit)
    - HubSpot list name and list ID
    - PAT token name used (not the token value)
    - PAT expiry date
    - The exact body payload (copy from the HTTP module body field)
  </action>

  <verify>
    <automated>
    Test the HTTP module in isolation using Make.com's "Run once" from within the HTTP module (without triggering the HubSpot list watch). Alternatively, test via curl from terminal:

    Replace PAT_TOKEN with the actual PAT:

    curl -s -w "\nHTTP:%{http_code}" \
      -X POST \
      -H "Authorization: Bearer PAT_TOKEN" \
      -H "Accept: application/vnd.github+json" \
      -H "X-GitHub-Api-Version: 2022-11-28" \
      -H "Content-Type: application/json" \
      -d '{
        "ref": "main",
        "inputs": {
          "contact_id": "99999999",
          "contact_email": "phase0-trigger-test@staffdomain.com"
        }
      }' \
      "https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches"

    Expected: HTTP 204 (or 422 if contact_id "99999999" does not exist — but 422 only occurs if Phase 1 campaign.yml validates inputs; the stub workflow accepts any string)

    For the stub workflow, expect 204. For a real workflow_dispatch, 204 means accepted.

    Then confirm in GitHub Actions:
    - Navigate to https://github.com/staffdomain-devops/Mid-Market/actions
    - A new run should appear triggered by the dispatch
    </automated>
  </verify>

  <acceptance_criteria>
    - Make.com scenario "Staff Domain Mid-Market — HubSpot to GitHub Dispatch" exists and is toggled ON
    - Module 1 is connected to the "Mid-Market Outreach Queue" HubSpot list
    - Module 2 HTTP POST URL is exactly: https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches
    - Module 2 body contains "ref": "main" and inputs with contact_id mapped from Module 1's contact ID field and contact_email mapped from Module 1's email field
    - Authorization header uses the PAT from Plan P01 (Fine-grained, actions:write scope), NOT the HubSpot Private App token
    - curl dispatch test returns 204
    - A workflow run appears in GitHub Actions after the test dispatch
    - Scenario ID, list name/ID, PAT name, PAT expiry, and body payload are documented for SUMMARY.md
  </acceptance_criteria>

  <done>Make.com scenario is active, configured with correct HubSpot list and GitHub dispatch payload. Manual dispatch test returns 204 and a workflow run appears in Actions.</done>
</task>

<task type="checkpoint:human-action">
  <name>Task 2: End-to-end Phase 0 verification — confirm all 4 ROADMAP success criteria</name>

  <read_first>
    ROADMAP.md Phase 0 "Success Criteria" section — all 4 criteria must be confirmed true.
    Plan 00-P01 SUMMARY.md — GitHub repo and secrets confirmation.
    Plan 00-P02 SUMMARY.md — HubSpot Private App and token confirmation.
    Plan 00-P03 SUMMARY.md — 17 custom property confirmation.
    This plan's Task 1 documentation — Make.com scenario confirmation.
  </read_first>

  <action>
  Run all four verification checks sequentially. Record pass/fail and the exact output for SUMMARY.md.

  ROADMAP Criterion 1: "GitHub repo staffdomain-devops/Mid-Market has all 4 secrets configured and a test curl to the workflow dispatch endpoint returns 204"

    Verification command (replace PAT_TOKEN):
      curl -s -o /dev/null -w "%{http_code}" \
        -X POST \
        -H "Authorization: Bearer PAT_TOKEN" \
        -H "Accept: application/vnd.github+json" \
        -H "X-GitHub-Api-Version: 2022-11-28" \
        -H "Content-Type: application/json" \
        -d '{"ref":"main","inputs":{"contact_id":"000000001","contact_email":"phase0-verify@staffdomain.com"}}' \
        https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches

    Expected: 204
    Also confirm in GitHub UI: Settings > Secrets and variables > Actions shows HUBSPOT_API_KEY, CHORUS_API_TOKEN, ANTHROPIC_API_KEY, TEAMS_WEBHOOK_URL all listed.

  ---

  ROADMAP Criterion 2: "HubSpot Private App token can read a test contact and list its properties via the API with all required scopes granted"

    Verification command (replace HUBSPOT_TOKEN and TEST_CONTACT_ID):
      curl -s -w "\nHTTP:%{http_code}" \
        -H "Authorization: Bearer HUBSPOT_TOKEN" \
        "https://api.hubapi.com/crm/v3/objects/contacts/TEST_CONTACT_ID?properties=firstname,lastname,email,jobtitle,company,industry,num_employees,city,country,website,hubspot_owner_id"

    Expected: 200 with all requested properties in the response (some may be null if not set on the contact — that is fine; the 200 confirms scope is working).

  ---

  ROADMAP Criterion 3: "All HubSpot custom contact properties exist in the portal and are writable via the API"

    Verification command (replace HUBSPOT_TOKEN):
      curl -s \
        -H "Authorization: Bearer HUBSPOT_TOKEN" \
        "https://api.hubapi.com/crm/v3/properties/contacts?archived=false" \
        | python3 -c "
      import sys, json
      props = json.load(sys.stdin)['results']
      expected = [
        'subject_1','subject_2','subject_3','subject_4','subject_5','subject_6','subject_7',
        'email_1','email_2','email_3','email_4','email_5','email_6','email_7',
        'sd_mm_sdr_notes','sd_mm_generated_date'
      ]
      found = {p['name'] for p in props}
      missing = [n for n in expected if n not in found]
      print('CRITERION 3:', 'PASS — all 17 properties present' if not missing else f'FAIL — missing: {missing}')
      "

    Expected: CRITERION 3: PASS -- all 17 properties present

  ---

  ROADMAP Criterion 4: "Make.com scenario is drafted with the correct workflow_dispatch POST payload documented and the PAT scope (actions:write) confirmed"

    Verification: manual confirmation (no automated check possible without Make.com API access)
    - Confirm the scenario is toggled ON in Make.com
    - Confirm the HTTP module body contains: ref, inputs.contact_id, inputs.contact_email
    - Confirm the PAT used has "Actions: Read and write" listed under its permissions (visible at https://github.com/settings/tokens when viewing Fine-grained PATs, or confirmed by the 204 response in Criterion 1)
    - Record the exact payload for SUMMARY.md

  ---

  Final Phase 0 gate: all 4 criteria must show PASS (or confirmed) before Phase 1 begins.
  </action>

  <verify>
    <automated>
    Run each curl/script above in sequence. The Phase 0 verification is considered complete when:
    - Criterion 1 curl returns 204
    - Criterion 2 curl returns 200
    - Criterion 3 Python script prints PASS
    - Criterion 4 is manually confirmed in Make.com UI
    </automated>
  </verify>

  <acceptance_criteria>
    - Criterion 1: curl returns exactly 204 (not 401, 403, 404, or 422)
    - Criterion 2: curl returns exactly 200 with firstname/email properties present in JSON body
    - Criterion 3: Python script outputs "CRITERION 3: PASS -- all 17 properties present"
    - Criterion 4: Make.com scenario is active, HTTP module body payload is documented in writing (screenshot or copy-paste in SUMMARY.md)
    - All 4 criteria confirmed in a single session so the state is coherent before Phase 1 begins
    - SUMMARY.md is written with all verification outputs before calling Phase 0 complete
  </acceptance_criteria>

  <done>All four ROADMAP Phase 0 success criteria confirmed. Phase 0 is complete and Phase 1 may begin.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| Make.com to GitHub API | PAT transmitted from Make.com's servers to GitHub over HTTPS; PAT stored in Make.com scenario as a credential |
| HubSpot list to Make.com | Make.com polls HubSpot via OAuth connection; new list member data (contact_id, email) leaves HubSpot and enters Make.com scenario |
| Make.com dispatch inputs to GitHub Actions | contact_id and contact_email are untrusted inputs from HubSpot CRM entering the GitHub Actions environment |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-00-P04-01 | Spoofing | GitHub PAT stored in Make.com | mitigate | Use Fine-grained PAT scoped to single repo + actions:write only; set expiry; rotate annually; record expiry date in SUMMARY.md for calendar reminder |
| T-00-P04-02 | Tampering | contact_id input from Make.com | mitigate | Phase 1 TRIGGER-02 validates contact_id and contact_email are non-empty before scripts run; fetch_hubspot.py validates the ID returns a real contact before writing |
| T-00-P04-03 | Repudiation | Which contact triggered which run | accept | GitHub Actions logs the inputs (contact_id, contact_email) on every run; acceptable audit trail for v1 |
| T-00-P04-04 | Information Disclosure | contact_email visible in GitHub Actions run inputs | mitigate | GitHub Actions input values are visible to all repo members; acceptable for internal pipeline; restrict repo access to SDR team and devops only |
| T-00-P04-05 | Denial of Service | Make.com floods GitHub Actions with duplicate dispatches | mitigate | Make.com scenario set to poll interval (not webhook); HubSpot static list membership is idempotent; GitHub Actions concurrent job limits provide natural throttle; monitor Actions queue in Phase 2 if volume exceeds 10 contacts/day |
  | T-00-P04-06 | Elevation of Privilege | PAT expiry leaves Make.com with stale token | mitigate | Record PAT expiry in SUMMARY.md and team password manager; set calendar reminder 2 weeks before expiry; Make.com will return 401 on dispatch (visible in scenario history) when token expires |
</threat_model>

<verification>
After both tasks complete:
1. Make.com scenario is ON and connected to "Mid-Market Outreach Queue" HubSpot list
2. curl dispatch test with PAT returns 204
3. All four ROADMAP Phase 0 success criteria confirmed with documented outputs
4. SUMMARY.md written with all verification results
</verification>

<success_criteria>
- Make.com scenario exists and is active with correct HubSpot list and GitHub dispatch configuration
- Dispatch payload documented: { "ref": "main", "inputs": { "contact_id": "{HubSpot contact ID}", "contact_email": "{contact email}" }}
- PAT scope confirmed as actions:write via 204 response
- Phase 0 end-to-end verification: all 4 ROADMAP success criteria confirmed PASS in a single session
- Phase 1 is unblocked — no external prerequisites remain outstanding
</success_criteria>

<output>
After completion, create `.planning/phases/00-pre-build-setup/00-P04-SUMMARY.md` with:
- Make.com scenario ID and URL
- HubSpot list name and list ID used
- Exact HTTP module body payload (copy-paste from Make.com)
- PAT name used and expiry date
- All four ROADMAP success criterion verification outputs (curl responses, Python script output)
- Phase 0 completion date and confirmation that Phase 1 is unblocked

Then update STATE.md:
- Phase: 0 complete, Phase: 1 ready
- Progress: Phase 0 complete
- Add decisions: all 4 ROADMAP Phase 0 criteria confirmed; HubSpot list name; Make.com scenario ID
</output>
