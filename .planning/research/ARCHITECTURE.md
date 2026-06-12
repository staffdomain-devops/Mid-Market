# Architecture Patterns: GitHub Actions AI Outreach Pipeline

**Domain:** Multi-step GitHub Actions data pipeline with external API calls and CRM write-back
**Researched:** 2026-06-12
**Overall confidence:** HIGH — patterns verified against official GitHub Actions documentation and community-confirmed best practices

---

## Recommended Architecture

The pipeline is a single-job, sequential-step workflow triggered by `workflow_dispatch`. All steps share a job-scoped execution environment. Inter-step communication uses `$RUNNER_TEMP` JSON files. Failure handling uses `if: failure()` conditional steps at the tail of the job.

```
Make.com (trigger)
    |
    | POST /repos/{owner}/{repo}/actions/workflows/campaign.yml/dispatches
    | inputs: contact_id, contact_email
    v
GitHub Actions: campaign.yml
    |
    +-- [Step 0]  Validate inputs (bash, fail-fast)
    |
    +-- [Step 1]  fetch_hubspot.py
    |                 reads:  env HUBSPOT_API_KEY, INPUT_CONTACT_ID, INPUT_CONTACT_EMAIL
    |                 writes: $RUNNER_TEMP/hubspot_contact.json
    |
    +-- [Step 2]  fetch_chorus.py
    |                 reads:  $RUNNER_TEMP/hubspot_contact.json, env CHORUS_API_TOKEN
    |                 writes: $RUNNER_TEMP/chorus_transcripts.json
    |
    +-- [Step 3]  compute_campaign_tokens.py
    |                 reads:  (system clock, no file deps)
    |                 writes: $RUNNER_TEMP/campaign_tokens.json
    |
    +-- [Step 4]  generate_campaign.py
    |                 reads:  $RUNNER_TEMP/hubspot_contact.json
    |                         $RUNNER_TEMP/chorus_transcripts.json
    |                         $RUNNER_TEMP/campaign_tokens.json
    |                         prompt_template.md (from workspace)
    |                 reads:  env ANTHROPIC_API_KEY
    |                 writes: $RUNNER_TEMP/campaign_output.json
    |
    +-- [Step 5]  write_hubspot.py
    |                 reads:  $RUNNER_TEMP/campaign_output.json
    |                 reads:  env HUBSPOT_API_KEY, INPUT_CONTACT_ID, INPUT_CONTACT_EMAIL
    |                 writes: HubSpot REST API (contact properties + engagement note)
    |
    +-- [Step 6]  Upload campaign_output.json as artifact (if: always(), 7-day retention)
    |
    +-- [Step 7]  Upload failed_contacts.json artifact (if: failure())
    |
    +-- [Step 8]  POST Teams/Slack webhook notification (if: failure())
```

---

## Component Boundaries

| Component | Responsibility | Owns | Reads From | Writes To |
|-----------|---------------|------|------------|-----------|
| **Make.com trigger** | Detect HubSpot list membership change; fire `workflow_dispatch` | — | HubSpot list webhook | GitHub Actions API |
| **campaign.yml** | Orchestration — step sequencing, secrets injection, error routing | Workflow state | `github.event.inputs.*`, repo secrets | RUNNER_TEMP (via steps), artifacts |
| **fetch_hubspot.py** | CRM data retrieval — contact properties, engagement history, deal data, Chorus IDs | `hubspot_contact.json` | HubSpot REST API, `HUBSPOT_API_KEY` | `$RUNNER_TEMP/hubspot_contact.json` |
| **fetch_chorus.py** | Call transcript retrieval with silent fallback | `chorus_transcripts.json` | `hubspot_contact.json`, Chorus API, `CHORUS_API_TOKEN` | `$RUNNER_TEMP/chorus_transcripts.json` |
| **compute_campaign_tokens.py** | Runtime token calculation (dates, timing context, campaign metadata) | `campaign_tokens.json` | System clock, env vars | `$RUNNER_TEMP/campaign_tokens.json` |
| **generate_campaign.py** | Prompt assembly, Claude API call, JSON output parsing and validation | `campaign_output.json` | All three RUNNER_TEMP files, `prompt_template.md`, `ANTHROPIC_API_KEY` | `$RUNNER_TEMP/campaign_output.json` |
| **write_hubspot.py** | CRM write-back — contact properties and engagement note creation | — | `campaign_output.json`, `HUBSPOT_API_KEY` | HubSpot REST API |
| **prompt_template.md** | Static AI instruction with `{{token.*}}` substitution placeholders | — | (static file) | (consumed by generate_campaign.py) |
| **DLQ / failure steps** | Failure evidence capture and notification | `failed_contacts.json` artifact | `$RUNNER_TEMP/failed_contacts.json` | GitHub artifact store, Teams webhook |

**Critical boundary rule:** Scripts never call each other directly. The workflow YAML is the only orchestrator. Each script is a black box: reads its inputs from RUNNER_TEMP or environment, produces its output to RUNNER_TEMP, then exits. This keeps scripts independently testable.

---

## Data Flow Direction

```
External world → Fetch scripts → RUNNER_TEMP → Generate script → RUNNER_TEMP → Write script → External world
```

More precisely:

1. **Inbound data:** HubSpot API and Chorus API data flows into RUNNER_TEMP via fetch scripts
2. **Token enrichment:** Campaign tokens computed and added to RUNNER_TEMP
3. **Synthesis:** generate_campaign.py reads all three RUNNER_TEMP files, synthesises with prompt template, produces campaign output
4. **Outbound data:** write_hubspot.py reads campaign output from RUNNER_TEMP, pushes to HubSpot

Data only flows forward. No step reads the output of a step that runs after it. No step modifies another step's output file.

### Why RUNNER_TEMP files over alternatives

| Mechanism | Max size | Survives job? | Best for |
|-----------|----------|--------------|---------|
| `GITHUB_OUTPUT` (step outputs) | ~1 MB hard cap | No | Small scalar values, flags |
| `GITHUB_ENV` | No documented cap, but env-var-per-value pattern | No | Simple key-value config across steps |
| `RUNNER_TEMP` JSON files | Runner disk (GBs) | No (cleared per job) | Large structured payloads, full JSON objects |
| Artifacts | Up to 10 GB | Yes (days–months) | Audit trail, post-run inspection |

HubSpot engagement history and call transcripts can easily exceed 1 MB. RUNNER_TEMP files are the correct choice for all inter-step JSON payloads in this pipeline. Step outputs and GITHUB_ENV are not appropriate here.

---

## GitHub Actions Patterns Used

### 1. workflow_dispatch with typed inputs

```yaml
on:
  workflow_dispatch:
    inputs:
      contact_id:
        type: string
        description: 'HubSpot contact numeric ID'
        required: true
      contact_email:
        type: string
        description: 'Contact email address (for DLQ and notifications)'
        required: true
```

`required: true` prevents blank-input dispatch from the GitHub UI. It does NOT prevent Make.com from sending an empty string via the API — a validation step is required to cover both paths.

### 2. Fail-fast input validation step

The first step in the job validates inputs before any API calls are made. Pass inputs through environment variables (not directly interpolated into shell) to prevent injection:

```yaml
- name: Validate inputs
  env:
    CONTACT_ID: ${{ github.event.inputs.contact_id }}
    CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
  run: |
    if [[ -z "$CONTACT_ID" ]]; then
      echo "::error::contact_id is required and cannot be empty"
      exit 1
    fi
    if ! [[ "$CONTACT_ID" =~ ^[0-9]+$ ]]; then
      echo "::error::contact_id must be a numeric HubSpot ID, got: $CONTACT_ID"
      exit 1
    fi
    if [[ -z "$CONTACT_EMAIL" ]]; then
      echo "::error::contact_email is required and cannot be empty"
      exit 1
    fi
```

This pattern is the community-verified best practice from the GitHub community discussion at https://github.com/orgs/community/discussions/48373. GitHub has no native declarative validation — it must happen in a step.

### 3. Secrets injected as environment variables per step

Secrets are never passed as command-line arguments (they would appear in process listings). They are injected as `env:` on each step that needs them:

```yaml
- name: Fetch HubSpot data
  env:
    HUBSPOT_API_KEY: ${{ secrets.HUBSPOT_API_KEY }}
    INPUT_CONTACT_ID: ${{ github.event.inputs.contact_id }}
    INPUT_CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
  run: python scripts/fetch_hubspot.py
```

Python reads them with `os.environ["HUBSPOT_API_KEY"]`. This is the only correct pattern — no secret files on disk, no args, no GITHUB_ENV (which would expose the key to all subsequent steps and is less precise about scope).

Each step receives only the secrets it needs. Steps that do not call a given API do not receive that API's key.

### 4. working-directory scoping

The workflow sets `defaults.run.working-directory` to the project subfolder. This means all `run:` steps resolve relative paths from that folder:

```yaml
defaults:
  run:
    working-directory: Mid Market/
```

`prompt_template.md` is then readable as a relative path within scripts. The `pip install` step also uses this directory to locate `requirements.txt`.

### 5. Python setup with pip caching

```yaml
- name: Set up Python
  uses: actions/setup-python@v5
  with:
    python-version: '3.12'
    cache: 'pip'
    cache-dependency-path: 'Mid Market/requirements.txt'
```

`cache-dependency-path` must explicitly point to the requirements file in the subfolder because `setup-python` searches the whole repo and behaviour is not guaranteed without it. Cache key is derived from the requirements file hash, so cache invalidates automatically when dependencies change.

### 6. Conditional failure steps

Two steps at the end of the job handle failures. Both use `if: failure()` which evaluates true if any previous step failed:

```yaml
- name: Upload failed contacts artifact
  if: failure()
  uses: actions/upload-artifact@v4
  with:
    name: failed-contacts-${{ github.run_id }}
    path: ${{ runner.temp }}/failed_contacts.json
    if-no-files-found: warn
    retention-days: 30

- name: Notify Teams on failure
  if: failure()
  env:
    TEAMS_WEBHOOK_URL: ${{ secrets.TEAMS_WEBHOOK_URL }}
    CONTACT_EMAIL: ${{ github.event.inputs.contact_email }}
    RUN_URL: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}
  run: python scripts/notify_failure.py
```

`if: failure()` is not equivalent to `if: always()`. The former only runs when a previous step failed; the latter runs regardless. Use `failure()` for alert steps and `always()` for the success artifact upload (to capture output even on partial failures).

The artifact name includes `${{ github.run_id }}` to make it unique across re-runs on the same contact.

### 7. Success artifact upload

```yaml
- name: Upload campaign output artifact
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: campaign-output-${{ github.run_id }}
    path: ${{ runner.temp }}/campaign_output.json
    if-no-files-found: warn
    retention-days: 7
```

`if: always()` ensures the artifact upload runs regardless of prior step status. `if-no-files-found: warn` prevents the upload step itself from failing if the generate step never produced output (i.e., the pipeline failed before Step 4).

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Passing large JSON via GITHUB_OUTPUT or GITHUB_ENV

**What goes wrong:** Step outputs have a ~1 MB documented cap. HubSpot engagement history with 12 months of emails easily exceeds this. The runner silently truncates or the step fails with an opaque error.

**Instead:** Write to `$RUNNER_TEMP/filename.json` from Python. Read with `json.load(open(os.path.join(os.environ["RUNNER_TEMP"], "filename.json")))`.

### Anti-Pattern 2: Directly interpolating `github.event.inputs.*` into shell commands

**What goes wrong:** A contact_id containing shell metacharacters (injected by a compromised Make.com scenario or misconfiguration) can execute arbitrary commands on the runner.

**Instead:** Always pass inputs through `env:` variables first, then reference the env var in the shell. GitHub's own security documentation mandates this pattern.

### Anti-Pattern 3: One monolithic script instead of discrete steps

**What goes wrong:** A single Python script that calls HubSpot, Chorus, Claude, and writes back provides no granularity in the GitHub Actions log. When it fails, you cannot tell which API call failed. Retry on rerun re-executes all API calls including successful ones.

**Instead:** Keep scripts at single-responsibility boundaries. Each step's log in the GitHub UI is labelled, timed, and independently foldable. A failed `fetch_chorus.py` step is immediately obvious, and the DLQ record names the failed step.

### Anti-Pattern 4: Sharing secrets via GITHUB_ENV across steps

**What goes wrong:** Writing a secret to GITHUB_ENV makes it available to every subsequent step in the job, including steps you add later that don't need it. Secrets should be scoped to the minimum necessary steps.

**Instead:** Inject secrets via `env:` at the individual step level, not at the job level or via GITHUB_ENV.

### Anti-Pattern 5: Using upload-artifact@v3

**What goes wrong:** v3 of the artifact actions was deprecated in April 2024 and removed from GitHub-hosted runners. Workflows using it will fail.

**Instead:** Use `actions/upload-artifact@v4` (current stable as of June 2026). Do not pin to a major version without also having a dependabot or renovation config to catch future deprecations.

### Anti-Pattern 6: Conditional artifact upload without `if-no-files-found: warn`

**What goes wrong:** If the workflow fails before the file is written (e.g., the fetch step crashes before writing to RUNNER_TEMP), the artifact upload step itself fails because it finds no files, and this secondary failure obscures the primary failure in the log.

**Instead:** Set `if-no-files-found: warn` on failure artifact uploads so the upload step succeeds even with no file, keeping the primary failure as the visible failure.

---

## Build Order (Suggested Phase Sequence)

The dependency chain determines the only viable build order:

```
1. Workflow skeleton + validation step
        ↓
2. fetch_hubspot.py  (no upstream script deps; enables testing of data shape)
        ↓
3. fetch_chorus.py  (reads hubspot_contact.json for conversation IDs)
        ↓
4. compute_campaign_tokens.py  (independent, but must exist before generate step)
        |
        └──────────────────────────────────┐
                                           ↓
5. prompt_template.md + generate_campaign.py  (reads all three upstream outputs)
        ↓
6. write_hubspot.py  (reads campaign_output.json)
        ↓
7. Failure handling steps (DLQ artifact + notification)
        ↓
8. HubSpot custom property creation  (pre-flight, not code — must exist before Step 6 writes)
```

**Rationale:**
- Steps 2 and 3 can be developed independently but Chorus depends on HubSpot data for conversation IDs
- Step 4 has no file dependencies; it can be built in parallel with Steps 2–3 in development
- Step 5 cannot be built until the output schemas of Steps 2, 3, and 4 are stable, because the prompt assembler concatenates all three
- Step 6 is blocked on Step 5's JSON output schema, because property names must match
- Step 7 (failure handling) can be implemented as a shell-only step first, then converted to a Python notifier
- HubSpot custom properties must be created in the HubSpot portal before the first real run of Step 6; this is a prerequisite, not a code deliverable

**Tip for incremental testing:** Each script can be run locally against real APIs by exporting `RUNNER_TEMP=/tmp` and the API key env vars. The RUNNER_TEMP abstraction makes local testing identical to CI execution.

---

## Scalability Considerations

This architecture handles one contact per workflow run. It does not need to scale horizontally — Make.com fires one `workflow_dispatch` per contact. GitHub's free-tier Actions minutes (2,000/month on free plans, unlimited on paid) are more than sufficient for the expected volume of enterprise contacts.

If batch processing is ever needed (e.g., backfilling a list), the natural extension is a separate "batch" workflow that reads a contact list and dispatches individual `workflow_dispatch` runs via the GitHub API — not a change to the single-contact pipeline itself.

---

## Sources

- [GitHub Actions Workflow Syntax — official docs](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions Workflow Commands (GITHUB_OUTPUT, GITHUB_ENV)](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)
- [Storing and sharing data with artifacts — official docs](https://docs.github.com/en/actions/tutorials/store-and-share-data)
- [actions/upload-artifact v4 README](https://github.com/actions/upload-artifact) — current version v7.0.1
- [RUNNER_TEMP temporary directory — nesin.io](https://nesin.io/blog/temp-directory-path-github-actions)
- [Input validation discussion — GitHub Community](https://github.com/orgs/community/discussions/48373)
- [GitHub Actions security best practices — StepSecurity](https://www.stepsecurity.io/blog/github-actions-security-best-practices)
- [GitHub Actions patterns and best practices — DEV Community](https://dev.to/thesius_code_7a136ae718b7/github-actions-workflows-github-actions-patterns-best-practices-pge)
- [Artifact actions v3 deprecation notice — GitHub Changelog](https://github.blog/changelog/2024-04-16-deprecation-notice-v3-of-the-artifact-actions/)
- [Building and testing Python — GitHub Docs](https://docs.github.com/en/actions/guides/building-and-testing-python)
