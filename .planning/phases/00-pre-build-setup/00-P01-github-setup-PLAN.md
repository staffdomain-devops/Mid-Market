---
plan: "00-P01"
phase: 0
title: "GitHub Repository and Secrets Setup"
wave: 1
depends_on: []
autonomous: false
files_modified: []
requirements: ["SETUP-01", "SETUP-02"]

must_haves:
  truths:
    - "GitHub repo staffdomain-devops/Mid-Market exists with Mid-Market/ subfolder present"
    - "All four GitHub Actions secrets are configured with non-empty values"
    - "A test workflow_dispatch curl to campaign.yml returns HTTP 204"
  artifacts:
    - path: "staffdomain-devops/Mid-Market (remote GitHub repo)"
      provides: "Repository hosting the pipeline code and workflow file"
    - path: ".github/workflows/campaign.yml (stub)"
      provides: "Target workflow file for dispatch endpoint to accept requests"
  key_links:
    - from: "Make.com scenario (Phase 0 P04)"
      to: "GitHub Actions API"
      via: "POST https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches"
      pattern: "204 response confirms PAT scope and repo existence"
    - from: "GitHub Actions secrets"
      to: "Phase 1 scripts"
      via: "env: injection per step in campaign.yml"
      pattern: "Secret names must match exactly: HUBSPOT_API_KEY, CHORUS_API_TOKEN, ANTHROPIC_API_KEY, TEAMS_WEBHOOK_URL"
---

<objective>
Create the GitHub repository `staffdomain-devops/Mid-Market`, scaffold the minimal directory structure, add the four required Actions secrets, and verify that the workflow dispatch endpoint responds with 204 using a PAT with `actions:write` scope.

Purpose: Phase 1 code cannot be pushed or executed without a repository, and all Phase 1 scripts depend on secrets injected via GitHub Actions environment variables. Missing or misnamed secrets cause silent runtime failures.

Output: Repository exists, Mid-Market/ subfolder exists, 4 secrets configured, 204 response confirmed.
</objective>

<execution_context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\REQUIREMENTS.md
</execution_context>

<context>
@C:\Users\irahfo\Outreach\Mid Market\.planning\ROADMAP.md
@C:\Users\irahfo\Outreach\Mid Market\.planning\STATE.md
@C:\Users\irahfo\Outreach\Mid Market\CLAUDE.md
</context>

<tasks>

<task type="checkpoint:human-action">
  <name>Task 1: Create GitHub repository and scaffold Mid-Market/ directory structure</name>

  <read_first>
    REQUIREMENTS.md section SETUP-01 — repo name, subfolder requirement.
    CLAUDE.md section "File Structure" — exact subfolder layout (Mid-Market/scripts/, prompt_template.md, requirements.txt).
    CLAUDE.md section "Architecture" — working-directory context for GitHub Actions.
  </read_first>

  <action>
  Log in to GitHub as the staffdomain-devops organisation owner (or an admin member).

  Step 1 — Create the repository:
  - Navigate to https://github.com/organizations/staffdomain-devops/repositories/new
  - Repository name: Mid-Market
  - Visibility: Private
  - Do NOT initialise with a README (you will push code from local)
  - Click "Create repository"

  Step 2 — Clone and scaffold locally:
  Clone the empty repo and create the required directory structure so that the workflow dispatch endpoint has a target file to reference:

    git clone https://github.com/staffdomain-devops/Mid-Market.git
    cd Mid-Market

  Create the placeholder file structure (exact paths per CLAUDE.md):

    mkdir -p Mid-Market/scripts
    mkdir -p .github/workflows

  Create a minimal stub workflow so the dispatch endpoint resolves (Phase 1 will replace this with the full workflow):

    cat > .github/workflows/campaign.yml << 'EOF'
    name: Campaign Generation
    on:
      workflow_dispatch:
        inputs:
          contact_id:
            description: "HubSpot contact numeric ID"
            required: true
          contact_email:
            description: "HubSpot contact email"
            required: true
    jobs:
      placeholder:
        runs-on: ubuntu-latest
        steps:
          - name: Placeholder
            run: echo "Phase 1 will replace this stub"
    EOF

  Create a stub requirements.txt in Mid-Market/:

    touch Mid-Market/requirements.txt
    touch Mid-Market/prompt_template.md

  Commit and push:

    git add .
    git commit -m "chore: scaffold repo structure for Phase 0"
    git push origin main

  Step 3 — Confirm the workflow file is visible in GitHub UI:
  - Navigate to https://github.com/staffdomain-devops/Mid-Market/actions
  - Confirm "Campaign Generation" appears in the workflow list
  </action>

  <verify>
    <automated>
    After push, run from local terminal (replace TOKEN with a PAT that has repo read scope):

    curl -s -o /dev/null -w "%{http_code}" \
      -H "Authorization: Bearer TOKEN" \
      https://api.github.com/repos/staffdomain-devops/Mid-Market/contents/.github/workflows/campaign.yml

    Expected: 200 (file exists in repo)
    </automated>
  </verify>

  <acceptance_criteria>
    - curl to /contents/.github/workflows/campaign.yml returns 200
    - Mid-Market/scripts/ directory is present in the repo (visible at https://github.com/staffdomain-devops/Mid-Market/tree/main/Mid-Market/scripts)
    - Mid-Market/requirements.txt exists in the repo
    - Mid-Market/prompt_template.md exists in the repo
    - GitHub Actions tab shows "Campaign Generation" workflow
  </acceptance_criteria>

  <done>Repository exists at github.com/staffdomain-devops/Mid-Market with Mid-Market/ subfolder scaffolded and campaign.yml stub merged to main.</done>
</task>

<task type="checkpoint:human-action">
  <name>Task 2: Create GitHub Personal Access Token and configure all four Actions secrets</name>

  <read_first>
    REQUIREMENTS.md section SETUP-02 — exact secret names and value formats.
    CLAUDE.md section "Secrets Required" — all four secret descriptions and format constraints.
    CLAUDE.md section "Critical Implementation Rules" rule 8 — TEAMS_WEBHOOK_URL must be Power Automate Workflow URL, NOT O365 Connector.
    STATE.md "Blockers/Concerns" — PAT scope must be actions:write (or repo for classic tokens).
  </read_first>

  <action>
  Step 1 — Create a GitHub Personal Access Token (PAT) for Make.com:
  This token is used by Make.com to trigger workflow_dispatch. It is NOT stored as an Actions secret — it is stored in Make.com (configured in Plan 04).

  For a Fine-grained PAT (recommended):
  - Navigate to https://github.com/settings/tokens?type=beta
  - Click "Generate new token"
  - Token name: make-com-campaign-dispatch
  - Resource owner: staffdomain-devops
  - Repository access: Only select repositories → Mid-Market
  - Permissions: Actions → Read and write (this grants actions:write)
  - Expiration: Set to 1 year (note the expiry date for rotation)
  - Click "Generate token"
  - COPY the token immediately — it is shown only once. Save to 1Password or equivalent.

  For a Classic PAT (alternative if fine-grained is unavailable):
  - Navigate to https://github.com/settings/tokens
  - Click "Generate new token (classic)"
  - Note: make-com-campaign-dispatch
  - Scopes: check "repo" (includes actions:write)
  - Expiration: 1 year
  - Copy and save token.

  Step 2 — Configure the four GitHub Actions secrets:
  Navigate to: https://github.com/staffdomain-devops/Mid-Market/settings/secrets/actions

  Add each secret with exactly these names (case-sensitive):

  Secret 1:
    Name:  HUBSPOT_API_KEY
    Value: [HubSpot Private App token — obtain from Plan 02 Task 1]
    Note: If Plan 02 is not yet complete, add a placeholder value now and UPDATE after Plan 02 finishes.

  Secret 2:
    Name:  CHORUS_API_TOKEN
    Value: Token XXXXXXXX
    Format: the literal string "Token " followed by the API token (with a space between "Token" and the hex string)
    Source: Chorus AI account settings → API Keys

  Secret 3:
    Name:  ANTHROPIC_API_KEY
    Value: [Anthropic API key from console.anthropic.com → API Keys]
    Format: starts with "sk-ant-"

  Secret 4:
    Name:  TEAMS_WEBHOOK_URL
    Value: [Power Automate Workflow URL]
    CRITICAL: This MUST be a Power Automate Workflow URL (format: https://prod-XX.westus.logic.azure.com:443/workflows/...)
    NOT an O365 Connector webhook (those URLs start with https://staffdomain.webhook.office.com/... — do NOT use these; O365 Connectors were retired March 31 2026)
    Source: Power Automate → Create a flow → "When a HTTP request is received" trigger → copy the POST URL

  Step 3 — Verify all 4 secrets appear in GitHub UI:
  - Refresh https://github.com/staffdomain-devops/Mid-Market/settings/secrets/actions
  - Confirm all four names appear in the "Repository secrets" list with "Updated X minutes ago"
  </action>

  <verify>
    <automated>
    Test the workflow dispatch endpoint using the PAT created in Step 1 (replace PAT_TOKEN with the actual token):

    curl -s -o /dev/null -w "%{http_code}" \
      -X POST \
      -H "Authorization: Bearer PAT_TOKEN" \
      -H "Accept: application/vnd.github+json" \
      -H "X-GitHub-Api-Version: 2022-11-28" \
      -H "Content-Type: application/json" \
      -d '{"ref":"main","inputs":{"contact_id":"test-123","contact_email":"test@staffdomain.com"}}' \
      https://api.github.com/repos/staffdomain-devops/Mid-Market/actions/workflows/campaign.yml/dispatches

    Expected response: 204 (no content — success)
    If 404: workflow file path is wrong or does not exist on main branch
    If 422: inputs schema mismatch — check campaign.yml inputs block
    If 401: PAT is invalid or expired
    If 403: PAT lacks actions:write scope
    </automated>
  </verify>

  <acceptance_criteria>
    - GitHub settings page at /settings/secrets/actions shows all four secret names: HUBSPOT_API_KEY, CHORUS_API_TOKEN, ANTHROPIC_API_KEY, TEAMS_WEBHOOK_URL
    - CHORUS_API_TOKEN value starts with "Token " (with a space) followed by the token string — confirm this by recalling what was pasted (the secret value cannot be read back from GitHub UI)
    - TEAMS_WEBHOOK_URL was sourced from Power Automate (URL pattern: https://prod-XX.*.logic.azure.com:443/workflows/...) NOT from an O365 Connector
    - curl workflow_dispatch command returns exactly 204
    - A run appears in https://github.com/staffdomain-devops/Mid-Market/actions showing the placeholder job ran (or is running)
    - PAT expiry date is recorded in team password manager for rotation reminder
  </acceptance_criteria>

  <done>All four secrets configured. curl to workflow_dispatch endpoint returns 204. PAT with actions:write scope confirmed functional.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| Local terminal to GitHub API | PAT transmitted over HTTPS; if leaked, attacker can trigger arbitrary workflow_dispatch runs |
| GitHub Actions secrets store to workflow steps | Secrets injected as env vars at runtime; masked in logs but accessible to any step in the job |
| Make.com to GitHub API | PAT stored in Make.com scenario connection; Make.com is a third-party SaaS |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-00-P01-01 | Spoofing | GitHub PAT | mitigate | Use Fine-grained PAT scoped to staffdomain-devops/Mid-Market + Actions:write only; not a classic repo-scoped token |
| T-00-P01-02 | Information Disclosure | GitHub Actions secrets | mitigate | Secrets are masked in logs by GitHub; never echo secret values in workflow steps; use `env:` injection per step, not global env |
| T-00-P01-03 | Elevation of Privilege | ANTHROPIC_API_KEY in secrets | mitigate | Anthropic key grants paid API access; restrict to staffdomain-devops org members only; rotate if any contributor leaves |
| T-00-P01-04 | Tampering | TEAMS_WEBHOOK_URL | accept | URL triggers a notification-only Power Automate flow; low-value target; no write access to business systems from this endpoint |
| T-00-P01-05 | Information Disclosure | PAT stored in Make.com | mitigate | Use Fine-grained PAT (not classic repo token) to minimise blast radius if Make.com is compromised; set expiry on PAT |
</threat_model>

<verification>
After both tasks complete:

1. curl to `https://api.github.com/repos/staffdomain-devops/Mid-Market/contents/.github/workflows/campaign.yml` returns 200
2. curl workflow_dispatch POST returns 204
3. GitHub Actions tab shows the stub workflow ran from the dispatch trigger
4. All four secret names appear in repo settings with non-zero ages
</verification>

<success_criteria>
- GitHub repo `staffdomain-devops/Mid-Market` exists with Mid-Market/ subfolder structure
- All 4 secrets configured with correct names (case-sensitive) and correct value formats
- PAT with actions:write scope confirmed via 204 response on workflow_dispatch endpoint
- TEAMS_WEBHOOK_URL is a Power Automate URL (not O365 Connector)
</success_criteria>

<output>
After completion, create `.planning/phases/00-pre-build-setup/00-P01-SUMMARY.md` with:
- Confirmation of repo URL
- Date secrets were configured
- PAT expiry date
- Workflow dispatch 204 confirmation
- Any deviations from this plan
</output>
