---
plan: "00-P03"
phase: 0
title: "HubSpot Custom Contact Properties"
wave: 2
depends_on: ["00-P02"]
autonomous: false
files_modified: []
requirements: ["SETUP-04"]

must_haves:
  truths:
    - "All 17 custom contact properties exist in HubSpot with correct field types"
    - "subject_1 through subject_7 are Single-line text type"
    - "email_1 through email_7 are Multi-line text type"
    - "sd_mm_sdr_notes is Multi-line text type"
    - "sd_mm_generated_date is Date type"
    - "All 17 properties are writable via the API using the Private App token"
  artifacts:
    - path: "HubSpot Settings > Properties > Contact properties (remote)"
      provides: "17 custom contact properties for Phase 1 write_hubspot.py to populate"
  key_links:
    - from: "write_hubspot.py PATCH /crm/v3/objects/contacts/{id}"
      to: "HubSpot contact record"
      via: "properties payload containing subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date"
      pattern: "400 on PATCH = property does not exist; 200 = property exists and is writable"
---

<objective>
Create all 17 custom HubSpot contact properties required by write_hubspot.py to store generated campaign content. Verify all properties are writable via the API.

Purpose: write_hubspot.py will PATCH contact properties on every pipeline run. If any property does not exist, HubSpot returns a 400 error that causes the entire pipeline to fail and write a DLQ entry. Missing properties are the most common cause of silent pipeline failures in Phase 1.

Output: 17 custom contact properties exist with correct names, group, and field types.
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
  <name>Task 1: Create the 17 custom contact properties in HubSpot</name>

  <read_first>
    REQUIREMENTS.md section SETUP-04 — exact property names and field types (Single-line text, Multi-line text, Date).
    REQUIREMENTS.md section WRITE-01 — confirms write_hubspot.py writes subject_1-4, email_1-4, sd_mm_sdr_notes, sd_mm_generated_date (note: properties subject_5-7 and email_5-7 are created now but written in v2 — they must still exist to avoid 400s if schema changes).
    CLAUDE.md section "HubSpot Custom Properties" — the complete property table.
  </read_first>

  <action>
  All 17 properties must be created under Contact object. Use one of the two methods below.

  --- METHOD A: HubSpot UI (slower but visual confirmation) ---

  Navigate to: HubSpot Settings (gear icon) > Properties > Contact properties
  Click "Create property" for each property below.

  For each property:
    - Object type: Contact
    - Group: Contact information (or create a new group "Staff Domain Mid-Market" for easier management)
    - Field type: as specified below
    - Label: same as the internal name (for clarity)
    - Internal name: exactly as specified (HubSpot will auto-prefix "hs_" — use the names below as the label and verify the internal name matches)

  IMPORTANT: HubSpot may auto-lowercase and strip special characters from internal names. After creating each property, click into it and confirm the "Internal name" field shows exactly the names in the list below.

  Properties to create (17 total):

  Group: Staff Domain Mid-Market (create this group first if using UI)

    1.  Internal name: subject_1         Field type: Single-line text
    2.  Internal name: subject_2         Field type: Single-line text
    3.  Internal name: subject_3         Field type: Single-line text
    4.  Internal name: subject_4         Field type: Single-line text
    5.  Internal name: subject_5         Field type: Single-line text
    6.  Internal name: subject_6         Field type: Single-line text
    7.  Internal name: subject_7         Field type: Single-line text
    8.  Internal name: email_1           Field type: Multi-line text
    9.  Internal name: email_2           Field type: Multi-line text
    10. Internal name: email_3           Field type: Multi-line text
    11. Internal name: email_4           Field type: Multi-line text
    12. Internal name: email_5           Field type: Multi-line text
    13. Internal name: email_6           Field type: Multi-line text
    14. Internal name: email_7           Field type: Multi-line text
    15. Internal name: sd_mm_sdr_notes   Field type: Multi-line text
    16. Internal name: sd_mm_generated_date  Field type: Date
    17. (check): confirm count is 17

  --- METHOD B: HubSpot API (faster, exact control over internal names) ---

  Use the Private App token from Plan P02 to create all properties via API.
  Replace HUBSPOT_TOKEN with the actual token.

  Run the following — one curl per property (or batch in a shell loop):

  Example for subject_1 (repeat for subject_2 through subject_7 with the same fieldType):

    curl -s -w "\nHTTP:%{http_code}" -X POST \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "name": "subject_1",
        "label": "Subject Line 1",
        "type": "string",
        "fieldType": "text",
        "groupName": "contactinformation",
        "description": "Generated email subject line 1 (Staff Domain Mid-Market)"
      }' \
      "https://api.hubapi.com/crm/v3/properties/contacts"

  For email_1 through email_7 (Multi-line text = textarea):

    curl -s -w "\nHTTP:%{http_code}" -X POST \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "name": "email_1",
        "label": "Email Body 1",
        "type": "string",
        "fieldType": "textarea",
        "groupName": "contactinformation",
        "description": "Generated email body 1 (Staff Domain Mid-Market)"
      }' \
      "https://api.hubapi.com/crm/v3/properties/contacts"

  For sd_mm_sdr_notes (Multi-line text):

    curl -s -w "\nHTTP:%{http_code}" -X POST \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "name": "sd_mm_sdr_notes",
        "label": "SDR Notes (Mid-Market)",
        "type": "string",
        "fieldType": "textarea",
        "groupName": "contactinformation",
        "description": "Generated SDR call notes (Staff Domain Mid-Market pipeline)"
      }' \
      "https://api.hubapi.com/crm/v3/properties/contacts"

  For sd_mm_generated_date (Date):

    curl -s -w "\nHTTP:%{http_code}" -X POST \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "name": "sd_mm_generated_date",
        "label": "Campaign Generated Date (Mid-Market)",
        "type": "date",
        "fieldType": "date",
        "groupName": "contactinformation",
        "description": "Date campaign was last generated by the Mid-Market pipeline"
      }' \
      "https://api.hubapi.com/crm/v3/properties/contacts"

  Expected HTTP status for each: 201 (created) or 409 (already exists — acceptable if re-running)
  </action>

  <verify>
    <automated>
    Retrieve the full list of custom contact properties and confirm all 17 are present:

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
    print('MISSING:', missing if missing else 'None')
    print('ALL PRESENT:', len(missing) == 0)
    "

    Expected output:
      MISSING: None
      ALL PRESENT: True

    If any names appear in MISSING: create those properties before proceeding.
    </automated>
  </verify>

  <acceptance_criteria>
    - Python verification script outputs "ALL PRESENT: True" with "MISSING: None"
    - subject_1 through subject_7 exist with fieldType "text" (Single-line text)
    - email_1 through email_7 exist with fieldType "textarea" (Multi-line text)
    - sd_mm_sdr_notes exists with fieldType "textarea"
    - sd_mm_generated_date exists with fieldType "date"
    - Total custom properties created: exactly 17 (the script checks all 17 names)
    - No properties were created with auto-modified internal names (e.g., "subject_1_1" or "hs_subject_1" — these would cause 400s in Phase 1)
  </acceptance_criteria>

  <done>All 17 custom contact properties created. Verification script confirms all names present with zero missing.</done>
</task>

<task type="checkpoint:human-action">
  <name>Task 2: Verify all custom properties are writable via a live PATCH call</name>

  <read_first>
    REQUIREMENTS.md section WRITE-01 — exact properties write_hubspot.py will PATCH on every run.
    REQUIREMENTS.md section SETUP-03 — confirms crm.objects.contacts.write scope is on the token.
  </read_first>

  <action>
  Perform a single PATCH call that exercises all 17 properties simultaneously on a test contact. This proves the properties exist AND are writable with the current token scope.

  Replace HUBSPOT_TOKEN and TEST_CONTACT_ID with real values:

    curl -s -w "\nHTTP:%{http_code}" \
      -X PATCH \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{
        "properties": {
          "subject_1": "Phase 0 test subject 1",
          "subject_2": "Phase 0 test subject 2",
          "subject_3": "Phase 0 test subject 3",
          "subject_4": "Phase 0 test subject 4",
          "subject_5": "Phase 0 test subject 5",
          "subject_6": "Phase 0 test subject 6",
          "subject_7": "Phase 0 test subject 7",
          "email_1": "Phase 0 test email body 1",
          "email_2": "Phase 0 test email body 2",
          "email_3": "Phase 0 test email body 3",
          "email_4": "Phase 0 test email body 4",
          "email_5": "Phase 0 test email body 5",
          "email_6": "Phase 0 test email body 6",
          "email_7": "Phase 0 test email body 7",
          "sd_mm_sdr_notes": "Phase 0 SDR notes verification test",
          "sd_mm_generated_date": "2026-06-12"
        }
      }' \
      "https://api.hubapi.com/crm/v3/objects/contacts/TEST_CONTACT_ID"

  Expected: HTTP 200 with contact object in response body showing updated properties.

  If 400: one or more property names are wrong or the field type does not accept the value — check the MISSING output from Task 1.
  If 403: token lacks crm.objects.contacts.write — revisit Plan P02.

  After the PATCH succeeds:
  - Open the test contact in HubSpot UI
  - Navigate to the contact's Properties tab
  - Search for "subject_1" — confirm value shows "Phase 0 test subject 1"
  - Search for "sd_mm_generated_date" — confirm date shows June 12 2026
  </action>

  <verify>
    <automated>
    Read back the properties after PATCH to confirm they were stored:

    curl -s \
      -H "Authorization: Bearer HUBSPOT_TOKEN" \
      "https://api.hubapi.com/crm/v3/objects/contacts/TEST_CONTACT_ID?properties=subject_1,email_1,sd_mm_sdr_notes,sd_mm_generated_date" \
      | python3 -c "
    import sys, json
    data = json.load(sys.stdin)
    props = data.get('properties', {})
    checks = {
      'subject_1': 'Phase 0 test subject 1',
      'email_1': 'Phase 0 test email body 1',
      'sd_mm_sdr_notes': 'Phase 0 SDR notes verification test',
    }
    for k, v in checks.items():
      match = props.get(k) == v
      print(f'{k}: {\"PASS\" if match else \"FAIL (got: \" + str(props.get(k)) + \")\"}'  )
    print('sd_mm_generated_date present:', 'sd_mm_generated_date' in props and props['sd_mm_generated_date'] is not None)
    "

    Expected output:
      subject_1: PASS
      email_1: PASS
      sd_mm_sdr_notes: PASS
      sd_mm_generated_date present: True
    </automated>
  </verify>

  <acceptance_criteria>
    - PATCH call returns HTTP 200
    - Read-back script outputs PASS for subject_1, email_1, sd_mm_sdr_notes
    - Read-back script outputs "sd_mm_generated_date present: True"
    - No 400 errors (which would indicate a property name mismatch)
    - HubSpot UI shows the test values on the contact record
  </acceptance_criteria>

  <done>All 17 custom properties confirmed writable. PATCH returns 200 and read-back confirms stored values match written values.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| write_hubspot.py to HubSpot contact properties | AI-generated content written as string properties; max length 65,535 chars for multi-line text |
| Custom property internal names to workflow | Property names are hardcoded in write_hubspot.py; name mismatch causes 400 at runtime |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-00-P03-01 | Tampering | AI-generated content written to contact properties | mitigate | write_hubspot.py hardcodes property names (WRITE-01); no user-controlled property names; content validated by Structured Outputs schema before write |
| T-00-P03-02 | Information Disclosure | email_1-7 bodies contain prospect research | accept | Properties visible to all HubSpot users with contact read access; acceptable for internal SDR use; not exposed externally |
| T-00-P03-03 | Denial of Service | email body truncation at 65,535 chars | mitigate | Phase 1 GEN-02 uses max_tokens=16384; GEN-03 checks stop_reason == max_tokens before parsing; typical 4-email output is well under 65,535 chars per field |
| T-00-P03-04 | Tampering | Property name collision with HubSpot standard properties | mitigate | All custom property names use distinct prefixes (sd_mm_) or are short unique names (subject_N, email_N) unlikely to collide with HubSpot built-ins; verified via GET /crm/v3/properties/contacts after creation |
</threat_model>

<verification>
After both tasks complete:
1. Verification script from Task 1 outputs "ALL PRESENT: True" with zero missing
2. PATCH call from Task 2 returns 200
3. Read-back from Task 2 shows PASS for all checked properties
4. sd_mm_generated_date accepts ISO date string format "YYYY-MM-DD"
</verification>

<success_criteria>
- All 17 custom contact properties exist with correct internal names and field types
- Single PATCH with all 17 properties returns 200 (not 400)
- Read-back confirms written values are stored correctly
- No property name auto-modification (e.g., HubSpot did not add prefix or suffix to any name)
</success_criteria>

<output>
After completion, create `.planning/phases/00-pre-build-setup/00-P03-SUMMARY.md` with:
- Confirmation of all 17 property internal names
- Field types confirmed (text/textarea/date)
- HTTP status codes from creation and PATCH verification
- Test contact ID used for verification (so it can be cleaned up)
- Method used (UI or API)
</output>
