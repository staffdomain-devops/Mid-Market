# Roadmap: Staff Domain Mid-Market Enterprise Outreach Automation

## Overview

Three phases deliver the complete outreach automation pipeline. Phase 0 configures every external prerequisite so that Phase 1 code can run against real APIs from day one without hitting 400s or 403s caused by missing properties or insufficient scopes. Phase 1 builds the entire end-to-end pipeline as a single indivisible block — because the dependency chain has no useful intermediate stopping point, a partial build produces nothing an SDR can act on. Phase 2 closes the feedback loop: SDRs review real outputs, prompt tuning happens from evidence, and Make.com goes live for production volume.

## Phases

**Phase Numbering:**
- Integer phases (0, 1, 2): Planned milestone work
- Decimal phases (1.1, 1.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 0: Pre-Build Setup** - Configure all external prerequisites (HubSpot, GitHub, Make.com) so Phase 1 can run against real APIs from day one
- [ ] **Phase 1: Core Pipeline Build** - Build the complete end-to-end pipeline; a single `workflow_dispatch` produces generated emails and SDR notes written to HubSpot
- [ ] **Phase 2: SDR Validation and Hardening** - SDR team reviews real outputs, prompt is tuned, Make.com trigger goes live for production volume

## Phase Details

### Phase 0: Pre-Build Setup
**Goal**: All external prerequisites in place so Phase 1 scripts can run against real APIs from day one
**Depends on**: Nothing (first phase)
**Requirements**: SETUP-01, SETUP-02, SETUP-03, SETUP-04, TRIGGER-01
**Success Criteria** (what must be TRUE):
  1. GitHub repo `staffdomain-devops/Mid-Market` has all 4 secrets configured and a test `curl` to the workflow dispatch endpoint returns 204
  2. HubSpot Private App token can read a test contact and list its properties via the API with all required scopes granted
  3. All HubSpot custom contact properties (`subject_1`-`subject_7`, `email_1`-`email_7`, `sd_mm_sdr_notes`, `sd_mm_generated_date`) exist in the portal and are writable via the API
  4. Make.com scenario is drafted with the correct `workflow_dispatch` POST payload documented and the PAT scope (`actions:write`) confirmed
**Plans**: 4 plans

Plans:

**Wave 1** *(parallel — independent systems)*
- [ ] 00-P01-github-setup-PLAN.md — GitHub repo scaffold + 4 Actions secrets + workflow_dispatch 204 verification
- [ ] 00-P02-hubspot-private-app-PLAN.md — HubSpot Private App with 7 CRM scopes + token write-scope verification

**Wave 2** *(blocked on Wave 1: P02 completion)*
- [ ] 00-P03-hubspot-properties-PLAN.md — 17 custom contact properties created and write-verified via API

**Wave 3** *(blocked on Wave 1 + Wave 2 completion)*
- [ ] 00-P04-makecom-trigger-PLAN.md — Make.com scenario + end-to-end Phase 0 success criteria verification

### Phase 1: Core Pipeline Build
**Goal**: End-to-end pipeline functional — a `contact_id` dispatch produces generated emails and SDR notes written to HubSpot
**Depends on**: Phase 0
**Requirements**: PIPE-01, PIPE-02, PIPE-03, PIPE-04, PIPE-05, FETCH-01, FETCH-02, FETCH-03, TOKEN-01, GEN-01, GEN-02, GEN-03, GEN-04, WRITE-01, WRITE-02, ERR-01, ERR-02, ERR-03, PROMPT-01, PROMPT-02, FILES-01, TRIGGER-02
**Success Criteria** (what must be TRUE):
  1. Manual `workflow_dispatch` with a real HubSpot `contact_id` completes all 5 pipeline steps with green checks in the Actions log
  2. Generated `campaign_output.json` artifact contains 4 email subjects/bodies and a populated `sdr_call_notes` object with `quick_brief` and `the_hook` fields
  3. HubSpot contact record shows all 4 subject and email properties populated and a new HTML engagement note created on the contact timeline
  4. Intentional failure (invalid `contact_id`) produces a `failed-contacts` artifact and a Teams notification fires with the contact email, failed step, and run URL
  5. `prompt_template.md` uses the Staff Domain Enterprise Account Engagement Prompt with correct `{{token.*}}` substitution and all six critical implementation patterns applied (max_retries=0, Structured Outputs, Retry-After ms conversion, stop_reason check, DLQ sentinel at startup, v3 Notes API)
**Plans**: TBD
**UI hint**: no

### Phase 2: SDR Validation and Hardening
**Goal**: Pipeline output is SDR-validated and production-ready; Make.com trigger live for production volume
**Depends on**: Phase 1
**Requirements**: (validation and hardening of Phase 1 deliverables — no new REQ-IDs)
**Success Criteria** (what must be TRUE):
  1. SDR team reviews at least 5 generated campaign outputs and signs off on quality for at least 4 of them
  2. Make.com scenario fires a live end-to-end run from a real HubSpot list addition and completes successfully
  3. At least one Chorus transcript is successfully fetched and its content is visible in the generated campaign output
  4. Teams notification fires on at least one intentional failure test and the payload is readable by the SDR manager
**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 0 → 1 → 2

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 0. Pre-Build Setup | 0/4 | Planned | - |
| 1. Core Pipeline Build | 0/TBD | Not started | - |
| 2. SDR Validation and Hardening | 0/TBD | Not started | - |
