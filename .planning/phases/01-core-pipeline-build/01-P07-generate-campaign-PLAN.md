---
plan: "01-P07"
phase: 1
title: "scripts/generate_campaign.py — Claude API Call and Campaign Generation"
wave: 4
depends_on: ["01-P03", "01-P04", "01-P05", "01-P06"]
autonomous: true
files_modified:
  - Mid-Market/scripts/generate_campaign.py
requirements: ["GEN-01", "GEN-02", "GEN-03"]

must_haves:
  truths:
    - "DLQ sentinel written before any file reads or API calls (retry_count=0, error_message='script_started')"
    - "Anthropic client initialised with max_retries=0 (NOT the SDK default of 2)"
    - "Claude called with output_config={format:{type:json_schema,schema:CAMPAIGN_OUTPUT_SCHEMA}} (Structured Outputs)"
    - "stop_reason checked BEFORE json.loads — if max_tokens raises ValueError with token count"
    - "All three upstream JSON files read from $RUNNER_TEMP"
    - "activity_history assembled from labelled blocks: emails, meeting notes, Chorus transcripts"
    - "{{token.*}} placeholders substituted via re.sub before API call"
    - "Post-processing strips em/en dashes from output strings"
    - "campaign_output.json written to $RUNNER_TEMP"
  artifacts:
    - path: "Mid-Market/scripts/generate_campaign.py"
      provides: "Claude API call and campaign generation — step 4 of pipeline"
      contains: "max_retries=0"
  key_links:
    - from: "Mid-Market/scripts/generate_campaign.py"
      to: "Mid-Market/prompt_template.md"
      via: "open('prompt_template.md').read() then re.sub token substitution"
      pattern: "prompt_template.md"
    - from: "Mid-Market/scripts/generate_campaign.py"
      to: "Anthropic claude-sonnet-4-6"
      via: "client.messages.create with output_config"
      pattern: "output_config"
---

<objective>
Create Mid-Market/scripts/generate_campaign.py, the fourth and highest-risk pipeline script. It reads all three upstream JSON files, assembles the activity history, substitutes tokens into prompt_template.md, calls Claude claude-sonnet-4-6 with Structured Outputs, validates the response, and writes campaign_output.json.

Purpose: This script is the core value-generating step. All six critical patterns from CLAUDE.md apply here: max_retries=0, Structured Outputs API, stop_reason check, DLQ sentinel, em/en dash post-processing, and token substitution.

Output: $RUNNER_TEMP/campaign_output.json with email_1-4, sdr_call_notes, reasoning.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P02-SUMMARY.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-P06-SUMMARY.md
</context>

<interfaces>
Upstream JSON files:
```python
# hubspot_contact.json
{
  "contact_properties": {"firstname": str, "lastname": str, "jobtitle": str, "company": str,
                          "industry": str, "num_employees": str, "city": str, "country": str,
                          "website": str, "hubspot_owner_id": str, "hubspot_owner_firstname": str},
  "deal_stage": str,
  "email_history": [{"date": str, "direction": str, "body": str}],
  "meeting_engagements": [{"date": str, "title": str, "notes": str, "internal_notes": str, "attendees": list}],
  "chorus_conversation_ids": [str]
}

# chorus_transcripts.json — list of dicts or empty list
[{"conversation_id": str, "utterances": [{"speaker": str, "text": str}]}]

# campaign_tokens.json
{"current_date": str, "campaign_timing_context": str, "days_to_deadline": int}
```

Anthropic Structured Outputs call (RESEARCH.md Pattern 1 + Pattern 2):
```python
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=0)
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=16384,
    output_config={"format": {"type": "json_schema", "schema": CAMPAIGN_OUTPUT_SCHEMA}},
    system=SYSTEM_PROMPT,
    messages=[{"role": "user", "content": assembled_prompt}],
)
if response.stop_reason == "max_tokens":
    raise ValueError(f"Claude output truncated at {response.usage.output_tokens} tokens.")
output = json.loads(response.content[0].text)
```

Output written to $RUNNER_TEMP/campaign_output.json — same structure as CAMPAIGN_OUTPUT_SCHEMA.
</interfaces>

<tasks>

<task type="auto" tdd="true">
  <name>Task 1: Implement generate_campaign.py</name>
  <files>Mid-Market/scripts/generate_campaign.py</files>
  <read_first>
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (Pattern 1: Anthropic Client, Pattern 2: Structured Outputs API Call, Pattern 12: Token Namespace, Token substitution implementation section)
    - Mid-Market/CLAUDE.md (rules 1, 2, 3, 4, 5 — ALL CRITICAL for this script)
    - Mid-Market/scripts/utils.py (verify write_dlq, RETRY_KWARGS before implementing)
    - Mid-Market/prompt_template.md (review all {{token.*}} placeholders to build tokens dict)
  </read_first>
  <behavior>
    - Test 1: substitute_tokens("Hello {{token.contact.firstname}}", {"token.contact.firstname": "Jane"}) returns "Hello Jane"
    - Test 2: substitute_tokens("Hi {{token.contact.firstname}}", {}) raises ValueError with "Unresolved token" message
    - Test 3: assemble_activity_history with 2 emails and 1 meeting produces string with "=== EMAILS ===" and "=== MEETINGS ===" section headers
    - Test 4: assemble_activity_history with empty emails, meetings, transcripts returns non-empty string with section headers (not empty string)
    - Test 5: strip_banned_punctuation("Hello — World") returns "Hello - World" (em dash replaced with hyphen)
    - Test 6: strip_banned_punctuation("A–B") returns "A-B" (en dash replaced with hyphen)
    - Test 7: strip_banned_punctuation("Normal text") returns "Normal text" (unchanged)
    - Test 8: apply_post_processing to output dict applies strip_banned_punctuation to all string values in email_1-4 subjects and bodies
  </behavior>
  <action>
    Create Mid-Market/scripts/generate_campaign.py implementing:

    IMPORTS:
    - json, os, re, sys
    - import anthropic
    - from tenacity import retry
    - from scripts.utils import write_dlq, RETRY_KWARGS

    CONSTANTS:
    - RUNNER_TEMP = os.environ.get("RUNNER_TEMP", "/tmp")
    - HUBSPOT_INPUT = os.path.join(RUNNER_TEMP, "hubspot_contact.json")
    - CHORUS_INPUT = os.path.join(RUNNER_TEMP, "chorus_transcripts.json")
    - TOKENS_INPUT = os.path.join(RUNNER_TEMP, "campaign_tokens.json")
    - CAMPAIGN_OUTPUT = os.path.join(RUNNER_TEMP, "campaign_output.json")
    - STEP_NAME = "generate_campaign"
    - PROMPT_TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "..", "prompt_template.md")

    CAMPAIGN_OUTPUT_SCHEMA (per RESEARCH.md Pattern 2):
    {
      "type": "object",
      "properties": {
        "email_1": {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]},
        "email_2": {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]},
        "email_3": {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]},
        "email_4": {"type": "object", "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}, "required": ["subject", "body"]},
        "sdr_call_notes": {
          "type": "object",
          "properties": {
            "quick_brief": {"type": "string"},
            "the_hook": {"type": "string"},
            "call_1_opening": {"type": "string"},
            "call_1_questions": {"type": "array", "items": {"type": "string"}},
            "objection_handling": {"type": "string"}
          },
          "required": ["quick_brief", "the_hook"]
        },
        "reasoning": {"type": "object"}
      },
      "required": ["email_1", "email_2", "email_3", "email_4", "sdr_call_notes", "reasoning"]
    }

    HELPER: substitute_tokens(template: str, tokens: dict) -> str
    - Use re.sub(r"\{\{([\w.]+)\}\}", replacer, template)
    - replacer: key = match.group(1); if key not in tokens: raise ValueError(f"Unresolved token: {{{{{key}}}}}"); return str(tokens[key])

    HELPER: assemble_activity_history(emails: list, meetings: list, transcripts: list) -> str
    - Build labelled sections:
      === EMAILS (past 12 months) ===
      for each email: f"[{email['date']} {email['direction']}]\n{email['body']}\n---\n"
      (if no emails: "(no email history)")

      === MEETING NOTES (past 12 months) ===
      for each meeting: f"[{meeting['date']}] {meeting['title']}\nNotes: {meeting['notes']}\n---\n"
      (if no meetings: "(no meeting history)")

      === CHORUS CALL TRANSCRIPTS ===
      for each transcript: f"[Call {transcript['conversation_id']}]\n"
        for each utterance: f"{utterance['speaker']}: {utterance['text']}\n"
      (if no transcripts: "(no call transcripts available)")
    - Return assembled string

    HELPER: strip_banned_punctuation(text: str) -> str
    - Replace em dash (U+2014, —) with hyphen-space: " - "
    - Replace en dash (U+2013, –) with hyphen: "-"
    - Return cleaned text

    HELPER: apply_post_processing(output: dict) -> dict
    - Apply strip_banned_punctuation to: output["email_1"]["subject"], output["email_1"]["body"],
      email_2, email_3, email_4 subjects and bodies
    - Apply to sdr_call_notes string fields (quick_brief, the_hook, call_1_opening, objection_handling)
    - Return modified output dict

    @retry(**RETRY_KWARGS) decorated function: call_claude(client, assembled_prompt: str) -> dict
    - Creates anthropic.Anthropic message — do NOT create client inside this function (avoid re-init on retry)
    - response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=16384,
        output_config={"format": {"type": "json_schema", "schema": CAMPAIGN_OUTPUT_SCHEMA}},
        messages=[{"role": "user", "content": assembled_prompt}]
      )
    - CRITICAL (CLAUDE.md rule 4): if response.stop_reason == "max_tokens":
        raise ValueError(f"Claude output truncated at {response.usage.output_tokens} tokens. "
                         f"Partial output start: {response.content[0].text[:200]}")
    - return json.loads(response.content[0].text)

    MAIN LOGIC:
    1. contact_id = os.environ.get("INPUT_CONTACT_ID", "unknown")
    2. contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    3. SENTINEL: write_dlq(contact_id, contact_email, STEP_NAME, "script_started", 0) — BEFORE any file reads
    4. Read all three input files:
       - hubspot_data = json.load(open(HUBSPOT_INPUT))
       - chorus_data = json.load(open(CHORUS_INPUT))
       - tokens_data = json.load(open(TOKENS_INPUT))
    5. Read prompt template: template = open(PROMPT_TEMPLATE_PATH).read()
    6. Assemble activity_history = assemble_activity_history(hubspot_data["email_history"], hubspot_data["meeting_engagements"], chorus_data)
    7. Build tokens dict (per RESEARCH.md Pattern 12 — ALL tokens must be present):
       contact = hubspot_data["contact_properties"]
       tokens = {
           "token.contact.firstname": contact.get("firstname", ""),
           "token.contact.lastname": contact.get("lastname", ""),
           "token.contact.jobtitle": contact.get("jobtitle", ""),
           "token.contact.company": contact.get("company", ""),
           "token.contact.industry": contact.get("industry", ""),
           "token.contact.num_employees": contact.get("num_employees", ""),
           "token.contact.city": contact.get("city", ""),
           "token.contact.country": contact.get("country", ""),
           "token.contact.website": contact.get("website", ""),
           "token.contact.hubspot_owner_firstname": contact.get("hubspot_owner_firstname", ""),
           "token.crm.full_activity_history": activity_history,
           "token.campaign.current_date": tokens_data["current_date"],
           "token.campaign.campaign_timing_context": tokens_data["campaign_timing_context"],
           "token.campaign.days_to_deadline": str(tokens_data["days_to_deadline"]),
       }
    8. assembled_prompt = substitute_tokens(template, tokens)
    9. CRITICAL (CLAUDE.md rule 1): client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=0)
       (max_retries=0 is MANDATORY — SDK default is 2; stacks with tenacity = 10-18 min silent hang)
    10. output = call_claude(client, assembled_prompt)
    11. output = apply_post_processing(output)
    12. Write output to CAMPAIGN_OUTPUT: json.dump(output, f, indent=2)
    13. Print f"Campaign generated for {contact.get('company','unknown')} — emails: 4, sdr_notes: present"

    EXCEPTION HANDLING:
    - Wrap steps 4-13 in try/except Exception as e
    - On exception: write_dlq(contact_id, contact_email, STEP_NAME, str(e), 0); raise

    if __name__ == "__main__": main()
  </action>
  <verify>
    <automated>cd /mnt/c/Users/irahfo/Outreach/Mid\ Market/Mid-Market && python3 -c "import scripts.generate_campaign; print('IMPORT OK')"</automated>
  </verify>
  <acceptance_criteria>
    - python3 -c "import scripts.generate_campaign" exits 0
    - grep "max_retries=0" Mid-Market/scripts/generate_campaign.py returns a match (CLAUDE.md rule 1 — CRITICAL)
    - grep "output_config" Mid-Market/scripts/generate_campaign.py returns a match (Structured Outputs API — CLAUDE.md rule 2)
    - grep "json_schema" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "stop_reason.*max_tokens\|max_tokens.*stop_reason" Mid-Market/scripts/generate_campaign.py returns a match (CLAUDE.md rule 4 — stop_reason check before json.loads)
    - grep "write_dlq" Mid-Market/scripts/generate_campaign.py returns a match at TOP of main() before any file reads
    - grep "prompt_template.md" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "token.crm.full_activity_history" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "strip_banned_punctuation\|em dash\|\\\\u2014" Mid-Market/scripts/generate_campaign.py returns a match (post-processing)
    - grep "campaign_output.json" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "RUNNER_TEMP" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "claude-sonnet-4-6" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "max_tokens=16384" Mid-Market/scripts/generate_campaign.py returns a match
    - grep "RETRY_KWARGS" Mid-Market/scripts/generate_campaign.py returns a match (retry on Anthropic calls)
    - grep "json.loads" Mid-Market/scripts/generate_campaign.py returns a match (parsing Structured Outputs response)
    - Verify stop_reason check appears BEFORE json.loads in file line order: the line number of "stop_reason" < line number of "json.loads"
  </acceptance_criteria>
  <done>generate_campaign.py exists, imports cleanly, calls Claude with max_retries=0 and output_config Structured Outputs, checks stop_reason before json.loads, assembles activity_history, substitutes all tokens, post-processes em/en dashes, writes campaign_output.json.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| CRM data (hubspot_contact.json) -> Anthropic API | Contact PII and call transcripts sent to external API |
| Anthropic API response -> campaign_output.json | AI-generated content written to CRM; hallucinations possible |
| {{token.*}} substitution -> assembled prompt | Token values from CRM injected into prompt; cannot alter Structured Outputs schema |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P07-01 | Information Disclosure | Contact PII sent to Anthropic API | accept | Anthropic processes data under DPA; necessary for personalisation; no alternative; Data Processing Agreement in place |
| T-P07-02 | Tampering | Unresolved {{token.*}} in prompt | mitigate | substitute_tokens raises ValueError on unresolved token; error propagates to DLQ before Claude is called |
| T-P07-03 | Denial of Service | Anthropic SDK double-retry hang | mitigate | max_retries=0 enforced (CLAUDE.md rule 1); tenacity provides sole retry authority; stop_after_delay(300) absolute ceiling |
| T-P07-04 | Tampering | Truncated output misdiagnosed as valid JSON | mitigate | stop_reason checked before json.loads (CLAUDE.md rule 4); truncation raises distinct ValueError with token count |
| T-P07-05 | Repudiation | AI output containing fabricated signals or overclaimed certifications | mitigate | System prompt in prompt_template.md hard-codes ISO 27001 only and no-fabrication guardrails; post-processing strips formatting violations; GUARDRAILS section in prompt is non-negotiable |
</threat_model>

<verification>
After task completes:
1. python3 -c "import scripts.generate_campaign" — exits 0
2. grep "max_retries=0" Mid-Market/scripts/generate_campaign.py — returns a match
3. grep "output_config" Mid-Market/scripts/generate_campaign.py — returns a match
4. grep "stop_reason" Mid-Market/scripts/generate_campaign.py — returns a match
5. grep "write_dlq" Mid-Market/scripts/generate_campaign.py — returns a match
6. grep "claude-sonnet-4-6" Mid-Market/scripts/generate_campaign.py — returns a match
</verification>

<success_criteria>
- generate_campaign.py imports cleanly
- max_retries=0 present (CRITICAL — grep must confirm)
- output_config with json_schema present (CRITICAL — grep must confirm)
- stop_reason == "max_tokens" check present before json.loads (CRITICAL — line order verified)
- DLQ sentinel written before any file reads
- All 13 {{token.*}} keys populated in tokens dict
- activity_history assembled from emails + meetings + transcripts
- Em/en dash post-processing applied to all output string fields
- campaign_output.json written to RUNNER_TEMP
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P07-SUMMARY.md`
</output>
