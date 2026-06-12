---
plan: "01-P05"
phase: 1
title: "scripts/compute_campaign_tokens.py — Runtime Token Computation"
wave: 2
depends_on: ["01-P01", "01-P02"]
autonomous: true
files_modified:
  - Mid-Market/scripts/compute_campaign_tokens.py
requirements: ["TOKEN-01"]

must_haves:
  truths:
    - "DLQ sentinel written before any computation (retry_count=0, error_message='script_started')"
    - "current_date emitted as ISO 8601 string (YYYY-MM-DD)"
    - "campaign_timing_context is one of: pre_eofy_full, pre_eofy_compressed, post_eofy"
    - "days_to_deadline is an integer (days until 30 June, negative after EOFY)"
    - "Output written to $RUNNER_TEMP/campaign_tokens.json"
  artifacts:
    - path: "Mid-Market/scripts/compute_campaign_tokens.py"
      provides: "Runtime token computation — step 3 of pipeline"
      contains: "campaign_timing_context"
  key_links:
    - from: "Mid-Market/scripts/compute_campaign_tokens.py"
      to: "$RUNNER_TEMP/campaign_tokens.json"
      via: "json.dump to TOKENS_OUTPUT path"
      pattern: "campaign_tokens.json"
---

<objective>
Create Mid-Market/scripts/compute_campaign_tokens.py, the third pipeline script. It computes runtime tokens that represent the current campaign timing context relative to Australian financial year end (30 June), then writes them to $RUNNER_TEMP/campaign_tokens.json for injection into the prompt template.

Purpose: Provides generate_campaign.py with timing context so the AI prompt can reference EOFY urgency accurately. Pure Python date logic — no external API calls.

Output: $RUNNER_TEMP/campaign_tokens.json with {current_date, campaign_timing_context, days_to_deadline}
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
Output schema for $RUNNER_TEMP/campaign_tokens.json:
```json
{
  "current_date": "2026-06-12",
  "campaign_timing_context": "pre_eofy_compressed",
  "days_to_deadline": 18
}
```

Token values consumed by generate_campaign.py as:
- token.campaign.current_date
- token.campaign.campaign_timing_context
- token.campaign.days_to_deadline
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement compute_campaign_tokens.py with EOFY timing logic</name>
  <files>Mid-Market/scripts/compute_campaign_tokens.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (TOKEN-01 requirement, RESEARCH.md Pattern 4: DLQ Sentinel, Pattern 10: RUNNER_TEMP)
    - Mid-Market/CLAUDE.md (Critical Implementation Rules — rule 5: DLQ sentinel)
    - Mid-Market/scripts/utils.py (write_dlq signature)
  </read_first>
  <behavior>
    - Test 1: compute_timing(date(2026, 3, 1)) returns ("pre_eofy_full", 121) — 121 days before 30 June
    - Test 2: compute_timing(date(2026, 6, 1)) returns ("pre_eofy_compressed", 29) — compressed window (< 30 days)
    - Test 3: compute_timing(date(2026, 7, 1)) returns ("post_eofy", -1) — day after EOFY
    - Test 4: compute_timing(date(2026, 6, 30)) returns ("pre_eofy_compressed", 0) — EOFY day itself
    - Test 5: compute_timing(date(2026, 12, 1)) returns ("post_eofy", -154) — well past EOFY
    - Test 6: current_date in output is formatted as YYYY-MM-DD (ISO 8601 date only, not datetime)
    - Test 7: days_to_deadline in output is an integer (not a string, not a float)
  </behavior>
  <action>
    Create Mid-Market/scripts/compute_campaign_tokens.py implementing:

    IMPORTS:
    - json, os, sys
    - from datetime import date, datetime, timezone
    - from scripts.utils import write_dlq

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - TOKENS_OUTPUT = os.path.join(RUNNER_TEMP, "campaign_tokens.json")
    - STEP_NAME = "compute_campaign_tokens"
    - COMPRESSED_WINDOW_DAYS = 30  # days before EOFY where campaign_timing_context switches to "pre_eofy_compressed"

    FUNCTION compute_timing(today: date) -> tuple[str, int]:
    - Compute next EOFY: date(today.year, 6, 30) if today.month <= 6 else date(today.year + 1, 6, 30)
    - days_to_eofy = (eofy - today).days
    - if days_to_eofy < 0: context = "post_eofy"
    - elif days_to_eofy <= COMPRESSED_WINDOW_DAYS: context = "pre_eofy_compressed"
    - else: context = "pre_eofy_full"
    - return (context, days_to_eofy)

    MAIN LOGIC:
    1. contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
    2. contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    3. SENTINEL: write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0) — BEFORE any logic
    4. today = date.today()  # Australian FY assumption; runner is UTC; near-EOFY edge cases acceptable
    5. context, days = compute_timing(today)
    6. output = {
         "current_date": today.isoformat(),  # YYYY-MM-DD
         "campaign_timing_context": context,
         "days_to_deadline": days,  # integer, can be negative post-EOFY
       }
    7. Write output to TOKENS_OUTPUT: json.dump(output, f, indent=2)
    8. Print f"Campaign tokens: {output}"

    EXCEPTION HANDLING:
    - Wrap steps 4-8 in try/except Exception as e
    - On exception: write_dlq(contact_id, contact_email, STEP_NAME, str(e), 0); raise

    NOTE: This script has no external API calls, so no tenacity retry needed. The only failure modes are env var absence (handled by .get defaults) and filesystem write failure.

    if __name__ == "__main__": main()
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "import scripts.compute_campaign_tokens; print('IMPORT OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "import scripts.compute_campaign_tokens" exits 0
    - grep "write_dlq" Mid-Market/scripts/compute_campaign_tokens.py returns a match at TOP of main()
    - grep "campaign_timing_context" Mid-Market/scripts/compute_campaign_tokens.py returns a match
    - grep "pre_eofy_full\|pre_eofy_compressed\|post_eofy" Mid-Market/scripts/compute_campaign_tokens.py returns 3 matches (all three context values present)
    - grep "days_to_deadline" Mid-Market/scripts/compute_campaign_tokens.py returns a match
    - grep "campaign_tokens.json" Mid-Market/scripts/compute_campaign_tokens.py returns a match
    - grep "isoformat" Mid-Market/scripts/compute_campaign_tokens.py returns a match (ISO 8601 date formatting)
    - grep "RUNNER_TEMP" Mid-Market/scripts/compute_campaign_tokens.py returns a match
    - Running: RUNNER_TEMP=/tmp INPUT_CONTACT_ID=123 INPUT_CONTACT_EMAIL=test@test.com python3 Mid-Market/scripts/compute_campaign_tokens.py exits 0 and writes /tmp/campaign_tokens.json
  </acceptance_criteria>
  <done>compute_campaign_tokens.py exists, imports cleanly, writes {current_date, campaign_timing_context, days_to_deadline} to $RUNNER_TEMP/campaign_tokens.json. DLQ sentinel written first. All three context values implemented.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| System clock -> campaign_tokens.json | No external inputs; pure date computation; minimal attack surface |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P05-01 | Tampering | campaign_tokens.json written to RUNNER_TEMP | accept | No external input influences token values; system clock only; RUNNER_TEMP is isolated runner filesystem |
| T-P05-02 | Information Disclosure | campaign_tokens.json in artifact | accept | Tokens contain only date/context strings; no PII or secrets; safe to include in campaign output artifact |
</threat_model>

<verification>
After task completes:
1. python3 -c "import scripts.compute_campaign_tokens" — exits 0
2. RUNNER_TEMP=/tmp INPUT_CONTACT_ID=123 INPUT_CONTACT_EMAIL=test@test.com python3 Mid-Market/scripts/compute_campaign_tokens.py — exits 0
3. python3 -c "import json; d=json.load(open('/tmp/campaign_tokens.json')); assert 'current_date' in d; assert 'campaign_timing_context' in d; assert isinstance(d['days_to_deadline'], int)" — exits 0
4. grep "pre_eofy_full\|pre_eofy_compressed\|post_eofy" Mid-Market/scripts/compute_campaign_tokens.py — returns 3 matches
</verification>

<success_criteria>
- compute_campaign_tokens.py imports cleanly
- DLQ sentinel written before any computation
- campaign_timing_context is one of three valid values
- current_date is YYYY-MM-DD ISO 8601 format
- days_to_deadline is an integer
- Output JSON written to $RUNNER_TEMP/campaign_tokens.json
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P05-SUMMARY.md`
</output>
