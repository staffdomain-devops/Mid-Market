---
plan: "01-P01"
phase: 1
title: "GitHub Actions Workflow Scaffold + requirements.txt"
wave: 1
depends_on: []
autonomous: true
files_modified:
  - .github/workflows/campaign.yml
  - Mid-Market/requirements.txt
requirements: ["PIPE-01", "PIPE-02", "PIPE-03", "PIPE-04", "PIPE-05", "FILES-01", "TRIGGER-02"]

must_haves:
  truths:
    - "campaign.yml exists with workflow_dispatch trigger accepting contact_id and contact_email inputs"
    - "Input validation step rejects empty contact_id, non-numeric contact_id, and empty contact_email with ::error:: annotations"
    - "All 5 pipeline script steps are declared with correct env: injection (no direct github.event.inputs.* interpolation in shell)"
    - "Upload artifact steps use actions/upload-artifact@v4 (not v3)"
    - "Failure notification step references TEAMS_WEBHOOK_URL (Power Automate format)"
    - "requirements.txt pins exact versions for all 6 dependencies"
  artifacts:
    - path: ".github/workflows/campaign.yml"
      provides: "GitHub Actions workflow definition with all 9 steps"
      contains: "actions/upload-artifact@v4"
    - path: "Mid-Market/requirements.txt"
      provides: "Exact-pinned Python dependencies"
      contains: "anthropic==0.109.1"
  key_links:
    - from: ".github/workflows/campaign.yml"
      to: "Mid-Market/scripts/*.py"
      via: "run: python scripts/<name>.py"
      pattern: "python scripts/"
    - from: "actions/setup-python@v6"
      to: "Mid-Market/requirements.txt"
      via: "cache-dependency-path: 'Mid-Market/requirements.txt'"
      pattern: "cache-dependency-path"
---

<objective>
Create the GitHub Actions workflow skeleton and Python requirements file. This plan produces the two foundational files that every other plan depends on: the workflow YAML that orchestrates all 5 pipeline steps, and the pinned dependency manifest.

Purpose: Establish the complete workflow structure — trigger, input validation, all 5 script steps with correct env injection, artifact upload, and failure handling — so Wave 2 and Wave 3 scripts can be wired in without structural changes to the YAML.

Output: `.github/workflows/campaign.yml` (complete skeleton) and `Mid-Market/requirements.txt` (6 exact-pinned dependencies).
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
</context>

<tasks>

<task type="auto">
  <name>Task 1: Create requirements.txt with exact-pinned dependencies</name>
  <files>Mid-Market/requirements.txt</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Standard Stack section — all exact pinned versions)
    - Mid-Market/CLAUDE.md (Python Stack section — version constraints)
  </read_first>
  <action>
    Create Mid-Market/requirements.txt with these exact version pins (== not >=):

    anthropic==0.109.1
    hubspot-api-client==12.0.0
    tenacity==9.1.4
    requests==2.32.3
    beautifulsoup4==4.14.3
    tiktoken==0.13.0

    Do NOT use >= ranges. These are CI-reproducible exact pins per RESEARCH.md Standard Stack section.
    Do NOT include anthropic>=0.30.0 (stale, 79 versions behind, output_config does not exist in 0.30.0).
    Do NOT include requests>=2.31.0 (has CVE-2024-35195 certificate bypass vulnerability).
    Add a comment at the top: "# Exact pins for CI reproducibility — see .planning/phases/01-core-pipeline-build/01-RESEARCH.md"
  </action>
  <verify>
    <automated>grep -c "anthropic==0.109.1" Mid-Market/requirements.txt && grep -c "hubspot-api-client==12.0.0" Mid-Market/requirements.txt && grep -c "tenacity==9.1.4" Mid-Market/requirements.txt</automated>
  </verify>
  <acceptance_criteria>
    - grep "anthropic==0.109.1" Mid-Market/requirements.txt returns a match (not anthropic>=0.30.0 or anthropic>=0.109.0)
    - grep "hubspot-api-client==12.0.0" returns a match
    - grep "tenacity==9.1.4" returns a match
    - grep "requests==2.32.3" returns a match
    - grep "beautifulsoup4==4.14.3" returns a match
    - grep "tiktoken==0.13.0" returns a match
    - File contains exactly 6 dependency lines (no extras)
    - All lines use == not >= (no range specifiers)
  </acceptance_criteria>
  <done>requirements.txt exists with 6 exact-pinned dependencies matching RESEARCH.md Standard Stack.</done>
</task>

<task type="auto">
  <name>Task 2: Create campaign.yml with complete workflow skeleton</name>
  <files>.github/workflows/campaign.yml</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Pattern 8: input validation, Pattern 11: workflow skeleton, Anti-Patterns section)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rules 3, 7, 8)
  </read_first>
  <action>
    Create .github/workflows/campaign.yml implementing the complete workflow skeleton per RESEARCH.md Pattern 11.

    WORKFLOW METADATA:
    - name: "Generate Outreach Campaign"
    - on: workflow_dispatch with two inputs:
      - contact_id: type string, description "HubSpot contact numeric ID", required: true
      - contact_email: type string, description "Contact email address (DLQ + notifications)", required: true
    - concurrency: group: "campaign-${{ github.event.inputs.contact_id }}", cancel-in-progress: false
    - defaults.run.working-directory: Mid-Market/
    - jobs.generate.runs-on: ubuntu-latest
    - jobs.generate.timeout-minutes: 15

    STEPS (in this exact order):

    Step 1 — actions/checkout@v4 (bare uses:, no with:)

    Step 2 — actions/setup-python@v6 with:
      python-version: '3.12'
      cache: 'pip'
      cache-dependency-path: 'Mid-Market/requirements.txt'
    (cache-dependency-path is relative to repo root, NOT to working-directory — this is critical per RESEARCH.md Pitfall 8)

    Step 3 — name: "Install dependencies", run: "pip install -r requirements.txt"

    Step 4 — name: "Validate inputs" per RESEARCH.md Pattern 8:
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
    (Use env: to pass inputs to shell — NEVER use ${{ github.event.inputs.contact_id }} directly in shell run: blocks — injection risk per RESEARCH.md Anti-Patterns)

    Step 5 — name: "Fetch HubSpot data":
      env:
        HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
        INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
        INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: python scripts/fetch_hubspot.py

    Step 6 — name: "Fetch Chorus transcripts":
      env:
        CHORUS_API_TOKEN: ${{ secrets.CHORUS_API_TOKEN }}
        INPUT_CHORUS_IDS: ''
        INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
        INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: python scripts/fetch_chorus.py

    Step 7 — name: "Compute campaign tokens":
      env:
        INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
        INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: python scripts/compute_campaign_tokens.py

    Step 8 — name: "Generate campaign":
      env:
        ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
        INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
        INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: python scripts/generate_campaign.py

    Step 9 — name: "Write to HubSpot":
      env:
        HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
        INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
        INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: python scripts/write_hubspot.py

    Step 10 — name: "Upload campaign output":
      if: always()
      uses: actions/upload-artifact@v4
      with:
        name: campaign-output-${{ github.run_id }}
        path: ${{ runner.temp }}/campaign_output.json
        if-no-files-found: warn
        retention-days: 7

    Step 11 — name: "Upload failed contacts DLQ":
      if: failure()
      uses: actions/upload-artifact@v4
      with:
        name: failed-contacts-${{ github.run_id }}
        path: ${{ runner.temp }}/failed_contacts.json
        if-no-files-found: ignore
        retention-days: 30

    Step 12 — name: "Notify Teams on failure":
      if: failure()
      env:
        TEAMS_WEBHOOK_URL: ${{ secrets.TEAMS_WEBHOOK_URL }}
        CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
        RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
        RUNNER_TEMP: ${{ runner.temp }}
      run: |
        DLQ_FILE="$RUNNER_TEMP/failed_contacts.json"
        if [ -f "$DLQ_FILE" ]; then
          FAILED_STEP=$(python3 -c "import json,sys; d=json.load(open('$DLQ_FILE')); print(d.get('failed_step','unknown'))" 2>/dev/null || echo "unknown")
          ERROR_MSG=$(python3 -c "import json,sys; d=json.load(open('$DLQ_FILE')); print(d.get('error_message','')[:200])" 2>/dev/null || echo "")
        else
          FAILED_STEP="unknown"
          ERROR_MSG="DLQ file not found"
        fi
        curl -s -X POST "$TEAMS_WEBHOOK_URL" \
          -H "Content-Type: application/json" \
          -d "{\"text\": \"Pipeline failed for $CONTACT_EMAIL at step $FAILED_STEP. Error: $ERROR_MSG. Run: $RUN_URL\"}"

    CRITICAL RULES:
    - actions/upload-artifact@v4 ONLY — v3 was retired Feb 2025 (CLAUDE.md rule 7)
    - TEAMS_WEBHOOK_URL must be Power Automate Workflow URL, NOT O365 Connector (CLAUDE.md rule 8)
    - All secrets injected via env: at step level — not globally
    - DLQ step uses if-no-files-found: ignore (not warn/error) per RESEARCH.md Pitfall note (prevents secondary failure masking primary)
    - Ensure .github/workflows/ directory exists (create it if needed)
  </action>
  <verify>
    <automated>grep -c "actions/upload-artifact@v4" .github/workflows/campaign.yml && grep -c "cancel-in-progress: false" .github/workflows/campaign.yml && grep -c "if-no-files-found: ignore" .github/workflows/campaign.yml</automated>
  </verify>
  <acceptance_criteria>
    - grep "actions/upload-artifact@v4" .github/workflows/campaign.yml returns 2 matches (campaign output + DLQ steps)
    - grep -v "v3" .github/workflows/campaign.yml — no v3 artifact action present
    - grep "python-version: '3.12'" .github/workflows/campaign.yml returns a match
    - grep "actions/setup-python@v6" returns a match (not v5)
    - grep "cache-dependency-path: 'Mid-Market/requirements.txt'" returns a match
    - grep "cancel-in-progress: false" returns a match
    - grep "timeout-minutes: 15" returns a match
    - grep "if-no-files-found: ignore" returns exactly 1 match (DLQ step only)
    - grep "if-no-files-found: warn" returns exactly 1 match (campaign output step)
    - grep "CONTACT_ID:" .github/workflows/campaign.yml shows env var injection (not direct interpolation in shell)
    - grep "::error::" returns 3 matches (3 validation error messages)
    - grep "TEAMS_WEBHOOK_URL" returns a match
    - File is valid YAML (python3 -c "import yaml; yaml.safe_load(open('.github/workflows/campaign.yml'))" exits 0)
  </acceptance_criteria>
  <done>campaign.yml exists with complete workflow skeleton: checkout, setup-python, install, validate inputs, 5 script steps with per-step env injection, upload-artifact@v4 for output + DLQ, Teams failure notification inline.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| Make.com -> GitHub Actions API | Untrusted external caller provides contact_id and contact_email as workflow_dispatch inputs |
| Workflow YAML -> shell run: blocks | GitHub Actions expressions injected into shell without env: indirection = command injection |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P01-01 | Injection | Validate inputs step / shell run: | mitigate | Pass github.event.inputs.* through env: vars first; never interpolate directly in shell run: blocks; validated in Pattern 8 |
| T-P01-02 | Tampering | contact_id value | mitigate | Regex validation ^[0-9]+$ rejects non-numeric values before any script runs; prevents path traversal via malformed IDs |
| T-P01-03 | Information Disclosure | TEAMS_WEBHOOK_URL in run: | mitigate | Webhook URL injected via env: from secrets; not logged or echoed; curl output suppressed with -s flag |
| T-P01-04 | Denial of Service | Concurrent runs for same contact_id | accept | concurrency group "campaign-{contact_id}" with cancel-in-progress: false queues runs; same contact cannot run twice simultaneously; low risk at current volume |
| T-P01-05 | Information Disclosure | HUBSPOT_API_KEY / ANTHROPIC_API_KEY in logs | mitigate | All secrets injected via secrets.* context; GitHub Actions automatically masks secret values in logs |
</threat_model>

<verification>
After both tasks complete:
1. python3 -c "import yaml; yaml.safe_load(open('.github/workflows/campaign.yml'))" — exits 0 (valid YAML)
2. grep -c "actions/upload-artifact@v4" .github/workflows/campaign.yml — returns 2
3. grep "anthropic==0.109.1" Mid-Market/requirements.txt — returns a match
4. grep "cancel-in-progress: false" .github/workflows/campaign.yml — returns a match
5. grep "if-no-files-found: ignore" .github/workflows/campaign.yml — returns 1 (DLQ step)
6. grep "timeout-minutes: 15" .github/workflows/campaign.yml — returns a match
</verification>

<success_criteria>
- requirements.txt: 6 exact-pinned dependencies, == only, anthropic==0.109.1
- campaign.yml: complete workflow with 12 steps, workflow_dispatch trigger, input validation, per-step env injection, upload-artifact@v4 x2, Teams failure notification
- No actions/upload-artifact@v3 present anywhere
- YAML parses cleanly with PyYAML
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P01-SUMMARY.md`
</output>
