---
plan: "01-P09"
phase: 1
title: "End-to-End Integration Verification"
wave: 6
depends_on: ["01-P06", "01-P07", "01-P08"]
autonomous: true
files_modified:
  - Mid-Market/scripts/__init__.py
  - Mid-Market/scripts/generate_campaign.py
  - Mid-Market/scripts/utils.py
  - Mid-Market/scripts/write_hubspot.py
  - .github/workflows/campaign.yml
requirements: ["PIPE-01", "PIPE-02", "PIPE-03", "PIPE-04", "PIPE-05", "FILES-01", "TRIGGER-02"]

must_haves:
  truths:
    - "All 6 Python files exist in Mid-Market/scripts/ and import cleanly"
    - "requirements.txt has 6 exact-pinned dependencies and pip install -r requirements.txt succeeds"
    - "campaign.yml passes YAML syntax validation and contains all required patterns"
    - "prompt_template.md contains all 13 token placeholders"
    - "All 5 pipeline scripts have DLQ sentinel as verified by grep"
    - "generate_campaign.py has max_retries=0 and output_config as verified by grep"
    - "write_hubspot.py has crm/v3/objects/notes and typeId 202 as verified by grep"
    - "utils.py has stop_after_delay(300) and secs/1000 ms conversion"
  artifacts:
    - path: "Mid-Market/scripts/__init__.py"
      provides: "Package init enabling from scripts.X import syntax"
      contains: ""
    - path: "Mid-Market/scripts/utils.py"
      provides: "Shared utilities"
      exports: ["write_dlq", "_is_retryable", "RetryAfterWait", "RETRY_KWARGS", "safe_truncate"]
    - path: "Mid-Market/scripts/fetch_hubspot.py"
      provides: "HubSpot CRM fetch"
      contains: "chorus.ai/meeting"
    - path: "Mid-Market/scripts/fetch_chorus.py"
      provides: "Chorus transcript fetch"
      contains: "chorus.ai/api/v1/conversations"
    - path: "Mid-Market/scripts/compute_campaign_tokens.py"
      provides: "Runtime token computation"
      contains: "campaign_timing_context"
    - path: "Mid-Market/scripts/generate_campaign.py"
      provides: "Claude AI generation"
      contains: "max_retries=0"
    - path: "Mid-Market/scripts/write_hubspot.py"
      provides: "HubSpot write-back"
      contains: "crm/v3/objects/notes"
    - path: "Mid-Market/prompt_template.md"
      provides: "Staff Domain enterprise prompt"
      contains: "{{token.crm.full_activity_history}}"
    - path: "Mid-Market/requirements.txt"
      provides: "Exact-pinned Python dependencies"
      contains: "anthropic==0.109.1"
    - path: ".github/workflows/campaign.yml"
      provides: "GitHub Actions workflow"
      contains: "actions/upload-artifact@v4"
  key_links:
    - from: ".github/workflows/campaign.yml"
      to: "Mid-Market/scripts/*.py"
      via: "run: python scripts/<name>.py with per-step env injection"
      pattern: "python scripts/"
---

<objective>
Run the full Phase 1 integration verification sweep. All scripts must import cleanly, all critical pattern grep checks must pass, YAML must be valid, and a dry-run simulation must confirm the complete data flow. This plan ensures all nine prior plans produced artifacts meeting their acceptance criteria before the phase is declared complete.

Purpose: Catch any integration gaps before attempting a real HubSpot test run. All verifications are automated grep/import checks — no real API calls required.

Output: Verified artifact set ready for Phase 2 live testing. Phase 1 SUMMARY written.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P01-SUMMARY.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P02-SUMMARY.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P07-SUMMARY.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P08-SUMMARY.md
</context>

<tasks>

<task type="auto">
  <name>Task 1: Run full critical-pattern verification sweep</name>
  <files>Mid-Market/scripts/__init__.py</files>
  <read_first>
    - Mid-Market/CLAUDE.md (all 8 Critical Implementation Rules — verify each is present in the correct file)
    - Mid-Market/scripts/generate_campaign.py (verify max_retries=0 and output_config are present)
    - Mid-Market/scripts/utils.py (verify stop_after_delay(300) and secs/1000 are present)
    - Mid-Market/scripts/write_hubspot.py (verify crm/v3/objects/notes and typeId 202 are present)
    - .github/workflows/campaign.yml (verify upload-artifact@v4 and input validation are present)
  </read_first>
  <action>
    Ensure Mid-Market/scripts/__init__.py exists (create as empty file if missing — required for "from scripts.X import" to work in all scripts).

    Run the following verification checks. For each check that FAILS, immediately fix the issue in the relevant file before proceeding to the next check. Document each fix made.

    CRITICAL PATTERN CHECKS (CLAUDE.md rules — all must pass):

    Rule 1: max_retries=0 in generate_campaign.py
    - grep "max_retries=0" Mid-Market/scripts/generate_campaign.py
    - MUST match. If missing: add max_retries=0 to anthropic.Anthropic() constructor call.

    Rule 2: Structured Outputs API in generate_campaign.py
    - grep "output_config" Mid-Market/scripts/generate_campaign.py
    - grep "json_schema" Mid-Market/scripts/generate_campaign.py
    - Both must match.

    Rule 3: Retry-After ms/1000 conversion in utils.py
    - grep "secs / 1000\|secs/1000" Mid-Market/scripts/utils.py
    - MUST match. If missing: add ms-to-seconds division in RetryAfterWait.__call__.

    Rule 4: stop_reason check before json.loads in generate_campaign.py
    - Verify line with "stop_reason" appears before line with "json.loads" in generate_campaign.py:
      python3 -c "
      lines = open('Mid-Market/scripts/generate_campaign.py').readlines()
      sr = next((i for i,l in enumerate(lines) if 'stop_reason' in l), None)
      jl = next((i for i,l in enumerate(lines) if 'json.loads' in l), None)
      assert sr is not None, 'MISSING: stop_reason check'
      assert jl is not None, 'MISSING: json.loads call'
      assert sr < jl, f'WRONG ORDER: stop_reason (line {sr}) must come before json.loads (line {jl})'
      print(f'stop_reason at line {sr}, json.loads at line {jl} — ORDER OK')
      "

    Rule 5: DLQ sentinel in each of the 5 pipeline scripts
    For each script in [fetch_hubspot, fetch_chorus, compute_campaign_tokens, generate_campaign, write_hubspot]:
    - grep "write_dlq.*script_started\|script_started.*write_dlq\|write_dlq" Mid-Market/scripts/{name}.py
    - MUST match in each.

    Rule 6: v3 Notes API + typeId 202 in write_hubspot.py
    - grep "crm/v3/objects/notes" Mid-Market/scripts/write_hubspot.py
    - grep "associationTypeId.*202\|typeId.*202" Mid-Market/scripts/write_hubspot.py
    - Both must match.

    Rule 7: actions/upload-artifact@v4 in campaign.yml
    - grep "upload-artifact@v4" .github/workflows/campaign.yml
    - MUST return 2 matches (campaign output + DLQ steps).
    - grep "upload-artifact@v3" .github/workflows/campaign.yml — MUST return 0 matches.

    Rule 8: TEAMS_WEBHOOK_URL present (Power Automate format usage comment or secret reference)
    - grep "TEAMS_WEBHOOK_URL" .github/workflows/campaign.yml
    - MUST match.

    STRUCTURAL CHECKS:

    File structure (FILES-01):
    - ls Mid-Market/scripts/ — must show: utils.py, fetch_hubspot.py, fetch_chorus.py, compute_campaign_tokens.py, generate_campaign.py, write_hubspot.py, __init__.py
    - ls Mid-Market/ | grep "requirements.txt\|prompt_template.md" — both must exist
    - ls .github/workflows/ | grep "campaign.yml" — must exist

    Import checks (all must exit 0):
    - python3 -c "from scripts.utils import write_dlq, _is_retryable, RetryAfterWait, RETRY_KWARGS, safe_truncate; print('utils OK')"
    - python3 -c "import scripts.fetch_hubspot; print('fetch_hubspot OK')"
    - python3 -c "import scripts.fetch_chorus; print('fetch_chorus OK')"
    - python3 -c "import scripts.compute_campaign_tokens; print('compute_tokens OK')"
    - python3 -c "import scripts.generate_campaign; print('generate_campaign OK')"
    - python3 -c "import scripts.write_hubspot; print('write_hubspot OK')"

    YAML validation:
    - python3 -c "import yaml; yaml.safe_load(open('.github/workflows/campaign.yml')); print('YAML OK')"

    Token placeholder check (PROMPT-01):
    For each token in [token.contact.firstname, token.contact.company, token.crm.full_activity_history, token.campaign.current_date, token.campaign.campaign_timing_context, token.campaign.days_to_deadline]:
    - grep "{{token.*}}" Mid-Market/prompt_template.md — must match each

    requirements.txt exact pin check:
    - grep "anthropic==0.109.1" Mid-Market/requirements.txt — must match (not >=)
    - grep "tenacity==9.1.4" Mid-Market/requirements.txt — must match
    - grep "stop_after_delay(300)" Mid-Market/scripts/utils.py — must match (not 60)

    DRY-RUN SIMULATION (no real API calls):
    - Create /tmp test JSON files and run each script with RUNNER_TEMP=/tmp in dry-run-friendly mode:
      export RUNNER_TEMP=/tmp
      export INPUT_CONTACT_ID=99999999
      export INPUT_CONTACT_EMAIL=test@test.com
      python3 -c "
      import json, os
      os.makedirs('/tmp', exist_ok=True)
      # Write minimal hubspot_contact.json
      json.dump({'contact_properties': {'firstname': 'Test', 'lastname': 'User', 'email': 'test@test.com',
                  'jobtitle': 'CFO', 'company': 'Test Corp', 'industry': 'Technology',
                  'num_employees': '500', 'city': 'Sydney', 'country': 'Australia',
                  'website': 'https://test.com', 'hubspot_owner_id': '1', 'hubspot_owner_firstname': 'Sarah'},
                  'deal_stage': 'no_deal', 'email_history': [], 'meeting_engagements': [],
                  'chorus_conversation_ids': []},
                open('/tmp/hubspot_contact.json', 'w'))
      # Write minimal chorus_transcripts.json
      json.dump([], open('/tmp/chorus_transcripts.json', 'w'))
      print('Test fixtures created')
      "

    Then run compute_campaign_tokens.py (only safe script to run without real APIs):
    - RUNNER_TEMP=/tmp INPUT_CONTACT_ID=99999999 INPUT_CONTACT_EMAIL=test@test.com python3 Mid-Market/scripts/compute_campaign_tokens.py
    - Verify /tmp/campaign_tokens.json contains current_date, campaign_timing_context, days_to_deadline

    Verify token substitution function in isolation:
    - python3 -c "
      import sys; sys.path.insert(0, 'Mid-Market')
      from scripts.generate_campaign import substitute_tokens
      result = substitute_tokens('Hello {{token.contact.firstname}}', {'token.contact.firstname': 'Jane'})
      assert result == 'Hello Jane', f'Expected \"Hello Jane\" got \"{result}\"'
      print('Token substitution: OK')
      "

    DOCUMENT: List any files that were fixed during this verification task in the task output.
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "from scripts.utils import write_dlq, _is_retryable, RETRY_KWARGS, safe_truncate; import scripts.fetch_hubspot, scripts.fetch_chorus, scripts.compute_campaign_tokens, scripts.generate_campaign, scripts.write_hubspot; print('ALL IMPORTS OK')"</automated>
  </verify>
  <acceptance_criteria>
    All of the following must pass (grep output confirmed, imports clean):
    - grep "max_retries=0" Mid-Market/scripts/generate_campaign.py — returns a match
    - grep "output_config" Mid-Market/scripts/generate_campaign.py — returns a match
    - grep "secs / 1000\|secs/1000" Mid-Market/scripts/utils.py — returns a match
    - grep "stop_after_delay(300)" Mid-Market/scripts/utils.py — returns a match (NOT 60)
    - grep "crm/v3/objects/notes" Mid-Market/scripts/write_hubspot.py — returns a match
    - grep "associationTypeId.*202" Mid-Market/scripts/write_hubspot.py — returns a match
    - grep -c "upload-artifact@v4" .github/workflows/campaign.yml — returns 2
    - grep "upload-artifact@v3" .github/workflows/campaign.yml — returns NO match
    - python3 -c "from scripts.utils import write_dlq, _is_retryable, RETRY_KWARGS, safe_truncate; import scripts.fetch_hubspot, scripts.fetch_chorus, scripts.compute_campaign_tokens, scripts.generate_campaign, scripts.write_hubspot; print('OK')" exits 0
    - python3 -c "import yaml; yaml.safe_load(open('.github/workflows/campaign.yml'))" exits 0
    - RUNNER_TEMP=/tmp INPUT_CONTACT_ID=123 INPUT_CONTACT_EMAIL=test@test.com python3 Mid-Market/scripts/compute_campaign_tokens.py exits 0
    - /tmp/campaign_tokens.json contains valid JSON with keys current_date, campaign_timing_context, days_to_deadline
    - grep "{{token.crm.full_activity_history}}" Mid-Market/prompt_template.md — returns a match
    - grep "anthropic==0.109.1" Mid-Market/requirements.txt — returns a match
    - All 5 pipeline scripts contain write_dlq call (grep confirmed in each)
  </acceptance_criteria>
  <done>All Phase 1 artifacts verified: 6 scripts import cleanly, all 8 CLAUDE.md critical patterns confirmed by grep, YAML is valid, token substitution works, compute_tokens runs end-to-end, prompt_template.md has all token placeholders, requirements.txt has exact pins.</done>
</task>

<task type="auto">
  <name>Task 2: Write Phase 1 completion documentation</name>
  <files>Mid-Market/.planning/phases/01-core-pipeline-build/01-PHASE-SUMMARY.md</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/ (all SUMMARY.md files from P01-P08)
    - Mid-Market/.planning/ROADMAP.md (Phase 1 success criteria)
  </read_first>
  <action>
    Create .planning/phases/01-core-pipeline-build/01-PHASE-SUMMARY.md documenting:

    1. Phase completion status
    2. All files created (9 artifacts: 6 scripts, utils, prompt_template.md, requirements.txt, campaign.yml)
    3. Critical patterns implemented (list all 8 CLAUDE.md rules and which file implements each)
    4. Known limitations / open questions from RESEARCH.md (Chorus /api/v1/me endpoint assumption, v1 engagements read endpoint status)
    5. Phase 2 prerequisites: live HubSpot test with real contact_id required; Chorus token format must be confirmed (includes "Token " prefix already)
    6. Verification status: all acceptance criteria passed

    Also update .planning/ROADMAP.md to change Phase 1 status:
    - Change "Plans**: TBD" to "Plans**: 9 plans"
    - Add plan list with completion checkboxes
    - Change phase status from "Not started" to "Complete" in the progress table
  </action>
  <verify>
    <automated>ls /mnt/c/Users/irahfo/Outreach/Mid\ Market/.planning/phases/01-core-pipeline-build/01-PHASE-SUMMARY.md 2>/dev/null && echo "EXISTS" || echo "MISSING"</automated>
  </verify>
  <acceptance_criteria>
    - .planning/phases/01-core-pipeline-build/01-PHASE-SUMMARY.md exists
    - File lists all 8 CLAUDE.md critical patterns with implementation file references
    - File lists the 3 open questions from RESEARCH.md (Chorus /me endpoint, v1 engagements read, notify_failure.py approach)
    - ROADMAP.md Phase 1 plan count updated from "TBD" to "9 plans"
  </acceptance_criteria>
  <done>Phase 1 completion documented. ROADMAP.md updated. Ready for Phase 2: SDR Validation and live HubSpot test run.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| Dry-run test fixtures -> Python scripts | Synthetic test data used for import and function verification; no real CRM data |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P09-01 | Information Disclosure | Test fixtures in /tmp | accept | Test contact_id (99999999) is not a real HubSpot ID; /tmp is ephemeral developer machine storage; no PII in test fixtures |
| T-P09-02 | Repudiation | Phase declared complete without full live test | accept | Phase 1 verifies all code patterns and static checks; live API test is Phase 2 prerequisite (SDR Validation); this is a deliberate phase boundary |
</threat_model>

<verification>
After both tasks complete:
1. All 6 Mid-Market/scripts/*.py files exist and import cleanly
2. All 8 CLAUDE.md critical pattern greps pass
3. YAML is valid per PyYAML parse
4. compute_campaign_tokens.py runs end-to-end with test env vars
5. 01-PHASE-SUMMARY.md exists
6. ROADMAP.md Phase 1 updated to "9 plans"
</verification>

<success_criteria>
- All imports clean (python3 -c "import scripts.X" exits 0 for all 6 scripts)
- All 8 CLAUDE.md critical patterns verified by grep in correct files
- YAML valid
- No upload-artifact@v3 present anywhere
- stop_after_delay(300) in utils.py (not 60)
- stop_reason check before json.loads in generate_campaign.py (line order verified)
- Phase 1 PHASE-SUMMARY.md written
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P09-SUMMARY.md`
</output>
