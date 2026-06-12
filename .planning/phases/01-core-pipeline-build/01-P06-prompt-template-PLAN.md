---
plan: "01-P06"
phase: 1
title: "prompt_template.md — Staff Domain Enterprise Prompt Adaptation"
wave: 3
depends_on: ["01-P03", "01-P04", "01-P05"]
autonomous: true
files_modified:
  - Mid-Market/prompt_template.md
requirements: ["GEN-04", "PROMPT-01", "PROMPT-02"]

must_haves:
  truths:
    - "All {{token.contact.*}}, {{token.crm.full_activity_history}}, and {{token.campaign.*}} placeholders present"
    - "ROLE, PRIME DIRECTIVE, OPERATING BELIEFS, STAFF DOMAIN KNOWLEDGE BASE, AUSTRALIAN CONTEXT TRIGGERS sections preserved verbatim from source"
    - "STEP 1 (HubSpot MCP read) and STEP 2 (live external research) replaced with token-injection instructions"
    - "OUTPUT FORMAT section replaced with JSON output schema instruction (email_1-4, sdr_call_notes, reasoning)"
    - "GUARDRAILS section preserved verbatim (ISO 27001 only, no em/en dashes, soft CTA only)"
    - "System prompt block present with: Australian English, no em/en dashes, ISO 27001 only, no fabricated signals"
  artifacts:
    - path: "Mid-Market/prompt_template.md"
      provides: "Staff Domain enterprise prompt adapted for token substitution"
      contains: "{{token.crm.full_activity_history}}"
  key_links:
    - from: "Mid-Market/prompt_template.md"
      to: "Mid-Market/scripts/generate_campaign.py"
      via: "open('prompt_template.md').read(); re.sub({{token.*}} placeholders)"
      pattern: "token.contact"
---

<objective>
Create Mid-Market/prompt_template.md by adapting staff_domain_enterprise_single_prompt.md to the token-substitution pipeline format. Replace HubSpot MCP read steps and live research steps with token references. Replace the markdown OUTPUT FORMAT section with the JSON output schema for Structured Outputs. Preserve all strategic content verbatim.

Purpose: The prompt template is the AI's instructions. It must deliver the full Staff Domain enterprise engagement strategy while accepting pre-computed context via {{token.*}} placeholders instead of performing its own data lookups.

Output: Mid-Market/prompt_template.md with complete prompt, token placeholders, and JSON output schema.
</objective>

<execution_context>
@$HOME/.claude/get-shit-done/workflows/execute-plan.md
@$HOME/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@Mid-Market/staff_domain_enterprise_single_prompt.md
@Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md
@Mid-Market/CLAUDE.md
</context>

<tasks>

<task type="auto">
  <name>Task 1: Create prompt_template.md by adapting the source prompt</name>
  <files>Mid-Market/prompt_template.md</files>
  <read_first>
    - Mid-Market/staff_domain_enterprise_single_prompt.md (SOURCE — read in full before writing anything)
    - Mid-Market/.planning/phases/01-core-pipeline-build/01-RESEARCH.md (prompt_template.md Adaptation Guide section, Pattern 12: Token Namespace)
    - Mid-Market/CLAUDE.md (Guardrails: ISO 27001 only, no em/en dashes, soft CTA only, Australian English)
  </read_first>
  <action>
    Create Mid-Market/prompt_template.md by transforming staff_domain_enterprise_single_prompt.md per the Adaptation Guide in RESEARCH.md.

    STRUCTURE of prompt_template.md:

    Section 1 — SYSTEM PROMPT BLOCK (new, prepend before everything else):
    Add a system-level instruction block at the very top:
    ```
    # SYSTEM
    You are Staff Domain's Enterprise Account Strategist operating in automated pipeline mode.
    You have been provided all required account context via pre-computed tokens — do NOT attempt to fetch data, browse the web, or call external tools.
    Language: Australian English only. No em dashes or en dashes as separators (use a comma, colon, or full stop instead).
    Certifications: Staff Domain holds ISO 27001 only. Never mention SOC 2, HIPAA, PCI DSS, or ISO 9001.
    Fabrication: Never fabricate a signal, stat, or saving figure. Use only what is present in {{token.crm.full_activity_history}} and the contact properties.
    Output: Return only the JSON object specified in the OUTPUT SCHEMA section. No preamble, no markdown, no explanation.
    ```

    Section 2 — CONTACT AND ACCOUNT CONTEXT (new, replace STEP 1 and STEP 2):
    ```
    ## CONTACT AND ACCOUNT CONTEXT (pre-loaded — no data fetching required)

    Triggering contact:
    - Name: {{token.contact.firstname}} {{token.contact.lastname}}
    - Title: {{token.contact.jobtitle}}
    - Company: {{token.contact.company}}
    - Industry: {{token.contact.industry}}
    - Headcount: {{token.contact.num_employees}}
    - Location: {{token.contact.city}}, {{token.contact.country}}
    - Website: {{token.contact.website}}
    - Assigned SDR: {{token.contact.hubspot_owner_firstname}}

    Campaign timing context:
    - Today's date: {{token.campaign.current_date}}
    - Campaign period: {{token.campaign.campaign_timing_context}}
    - Days to EOFY deadline: {{token.campaign.days_to_deadline}}

    Full CRM and call activity history (emails, meeting notes, Chorus transcripts — past 12 months):
    {{token.crm.full_activity_history}}

    Use this activity history to:
    1. Determine if we have spoken to this contact or company before
    2. Identify any offshoring signals, intent, or objections already raised
    3. Anchor the outreach in real, verified signals already in our records
    Do NOT invent signals not present in the activity history above.
    ```

    Section 3 — ROLE (verbatim from source, no changes):
    Copy the ## ROLE section exactly.

    Section 4 — PRIME DIRECTIVE (verbatim from source, no changes):
    Copy the ## PRIME DIRECTIVE section exactly.

    Section 5 — OPERATING BELIEFS (verbatim from source, no changes):
    Copy the ## OPERATING BELIEFS section exactly.

    Section 6 — STEP 3 — CLASSIFY THE ACCOUNT (verbatim from source, no changes):
    Renumber as "STEP 1 — CLASSIFY THE ACCOUNT" to reflect that steps 1 and 2 are now pre-computed.
    Copy the classification logic exactly (Track A / Track B / Uncertain, why it matters).

    Section 7 — STEP 4 — MAP THE BUYING COMMITTEE (verbatim from source, no changes):
    Renumber as "STEP 2 — MAP THE BUYING COMMITTEE".
    Copy the committee mapping section exactly.

    Section 8 — STAFF DOMAIN KNOWLEDGE BASE (verbatim from source, no changes):
    Copy the entire ## STAFF DOMAIN KNOWLEDGE BASE section exactly. This section is non-negotiable per CLAUDE.md.

    Section 9 — AUSTRALIAN CONTEXT TRIGGERS (verbatim from source, no changes):
    Copy the ## AUSTRALIAN CONTEXT TRIGGERS section exactly.

    Section 10 — STEP 5 — THE TWO-TRACK PLAYBOOK (renumbered to STEP 3):
    Copy the TWO-TRACK PLAYBOOK section exactly.

    Section 11 — STEP 6 — PER-PERSONA ANGLES (renumbered to STEP 4):
    Copy the PER-PERSONA ANGLES section exactly.

    Section 12 — STEP 7 — THE CONVERSION LADDER (renumbered to STEP 5):
    Copy the CONVERSION LADDER section exactly.

    Section 13 — STEP 8 — WRITE THE EMAIL SEQUENCE (renumbered to STEP 6):
    Copy the WRITE THE EMAIL SEQUENCE section exactly (including all 4 email descriptions, voice rules).

    Section 14 — OUTPUT SCHEMA (REPLACE the entire ## OUTPUT FORMAT section from source):
    ```
    ## OUTPUT SCHEMA

    Return exactly this JSON structure. No preamble, no markdown fences, no explanation — only the JSON object.
    The Structured Outputs API enforces this schema; any deviation will be rejected.

    {
      "reasoning": {
        "track_classification": "<Track A | Track B | Uncertain>",
        "track_evidence": "<evidence supporting classification>",
        "signal_used": "<the specific verified signal anchoring the outreach, or 'none — industry trigger used'>",
        "meeting_evidence_check": "<what prior contact evidence is in the activity history, or 'no prior contact found'>",
        "priority_persona": "<the primary target persona for email sequence>",
        "objection_anticipated": "<most likely first objection from this account>"
      },
      "email_1": {
        "subject": "<email subject line>",
        "body": "<full email body>"
      },
      "email_2": {
        "subject": "<email subject line>",
        "body": "<full email body>"
      },
      "email_3": {
        "subject": "<email subject line>",
        "body": "<full email body>"
      },
      "email_4": {
        "subject": "<email subject line>",
        "body": "<full email body>"
      },
      "sdr_call_notes": {
        "quick_brief": "<2-3 sentence account snapshot for the SDR>",
        "the_hook": "<the single strongest opening line for a cold call>",
        "call_1_opening": "<suggested opening after the hook>",
        "call_1_questions": ["<diagnostic question 1>", "<diagnostic question 2>", "<diagnostic question 3>"],
        "objection_handling": "<how to handle the most likely objection>"
      }
    }
    ```

    Section 15 — GUARDRAILS (verbatim from source, no changes):
    Copy the ## GUARDRAILS section exactly. This section is non-negotiable per CLAUDE.md.

    WHAT MUST NOT CHANGE from the source prompt (per RESEARCH.md Adaptation Guide):
    - ROLE section (identity)
    - PRIME DIRECTIVE (strategy)
    - OPERATING BELIEFS (governing rules)
    - STAFF DOMAIN KNOWLEDGE BASE (product facts, certifications, guardrails)
    - AUSTRALIAN CONTEXT TRIGGERS (statutory citations, statistics)
    - Account classification logic (Track A / Track B / Uncertain)
    - Buying committee mapping (all personas)
    - TWO-TRACK PLAYBOOK (TRACK A and TRACK B angles)
    - PER-PERSONA ANGLES table
    - CONVERSION LADDER
    - Email sequence rules (voice, no em-dashes, soft CTA, 4-email structure)
    - GUARDRAILS section

    WHAT MUST CHANGE:
    - Remove STEP 1 — READ HUBSPOT (via MCP) — replaced by {{token.*}} context block
    - Remove STEP 2 — LIVE EXTERNAL RESEARCH — replaced by activity history token instruction
    - Replace OUTPUT FORMAT markdown section with JSON OUTPUT SCHEMA section (above)
    - Add SYSTEM block at top
    - Add CONTACT AND ACCOUNT CONTEXT token block at top
  </action>
  <verify>
    <automated>grep -c "{{token.contact.firstname}}" Mid-Market/prompt_template.md && grep -c "{{token.crm.full_activity_history}}" Mid-Market/prompt_template.md && grep -c "{{token.campaign.current_date}}" Mid-Market/prompt_template.md</automated>
  </verify>
  <acceptance_criteria>
    - grep "{{token.contact.firstname}}" Mid-Market/prompt_template.md returns a match
    - grep "{{token.contact.lastname}}" returns a match
    - grep "{{token.contact.jobtitle}}" returns a match
    - grep "{{token.contact.company}}" returns a match
    - grep "{{token.contact.industry}}" returns a match
    - grep "{{token.contact.num_employees}}" returns a match
    - grep "{{token.contact.city}}" returns a match
    - grep "{{token.contact.country}}" returns a match
    - grep "{{token.contact.website}}" returns a match
    - grep "{{token.contact.hubspot_owner_firstname}}" returns a match
    - grep "{{token.crm.full_activity_history}}" returns a match
    - grep "{{token.campaign.current_date}}" returns a match
    - grep "{{token.campaign.campaign_timing_context}}" returns a match
    - grep "{{token.campaign.days_to_deadline}}" returns a match
    - grep "ISO 27001" Mid-Market/prompt_template.md returns a match
    - grep "SOC 2" Mid-Market/prompt_template.md returns a match (present in GUARDRAILS "never claim" context only — not claimed)
    - grep "sdr_call_notes" Mid-Market/prompt_template.md returns a match (JSON output schema present)
    - grep "quick_brief" Mid-Market/prompt_template.md returns a match
    - grep "the_hook" Mid-Market/prompt_template.md returns a match
    - grep -i "READ HUBSPOT.*MCP\|via MCP" Mid-Market/prompt_template.md returns NO match (MCP step removed)
    - grep "GUARDRAILS" Mid-Market/prompt_template.md returns a match (preserved)
    - grep "STAFF DOMAIN KNOWLEDGE BASE" Mid-Market/prompt_template.md returns a match (preserved)
    - grep "AUSTRALIAN CONTEXT TRIGGERS" Mid-Market/prompt_template.md returns a match (preserved)
    - grep "Track A\|Track B" Mid-Market/prompt_template.md returns matches (classification logic preserved)
    - grep "email_1.*subject\|email_1.*body" Mid-Market/prompt_template.md returns a match (JSON schema present)
  </acceptance_criteria>
  <done>prompt_template.md exists with all {{token.*}} placeholders, JSON output schema, SYSTEM block, and all strategic content from source prompt preserved verbatim. MCP/live-research steps removed. OUTPUT FORMAT replaced with JSON OUTPUT SCHEMA.</done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

| Boundary | Description |
|----------|-------------|
| {{token.crm.full_activity_history}} -> prompt | CRM data (PII, call transcripts) injected into AI prompt; no escaping applied |
| JSON output schema -> Structured Outputs API | Schema is a static contract; injected token content cannot alter the schema |

## STRIDE Threat Register

| Threat ID | Category | Component | Disposition | Mitigation Plan |
|-----------|----------|-----------|-------------|-----------------|
| T-P06-01 | Injection | {{token.*}} values in prompt | mitigate | Structured Outputs API (output_config + json_schema) enforces response schema regardless of prompt content; token values cannot cause schema violations |
| T-P06-02 | Information Disclosure | CRM data (contact properties) in prompt sent to Anthropic | accept | Anthropic processes data under DPA; contact data is necessary for campaign generation; no alternatives for this use case |
| T-P06-03 | Tampering | Prompt instructions modified to override guardrails | mitigate | Guardrails are hardcoded in prompt file version-controlled in git; no runtime modification of prompt file; token substitution only replaces {{token.*}} patterns |
</threat_model>

<verification>
After task completes:
1. grep -c "{{token.contact" Mid-Market/prompt_template.md — returns >= 10 (all contact token placeholders)
2. grep "{{token.crm.full_activity_history}}" Mid-Market/prompt_template.md — returns a match
3. grep "{{token.campaign.current_date}}" Mid-Market/prompt_template.md — returns a match
4. grep "sdr_call_notes" Mid-Market/prompt_template.md — returns a match
5. grep "GUARDRAILS" Mid-Market/prompt_template.md — returns a match
6. grep -i "via MCP" Mid-Market/prompt_template.md — returns NO match
</verification>

<success_criteria>
- prompt_template.md exists with all 13 {{token.*}} placeholders
- JSON output schema defines email_1-4 (subject+body), sdr_call_notes (quick_brief, the_hook, call_1_opening, call_1_questions, objection_handling), reasoning
- ROLE, PRIME DIRECTIVE, OPERATING BELIEFS, STAFF DOMAIN KNOWLEDGE BASE, AUSTRALIAN CONTEXT TRIGGERS, GUARDRAILS all preserved verbatim
- STEP 1 (MCP read) and STEP 2 (live research) removed; replaced by token context block
- SYSTEM block at top with Australian English, ISO 27001 only, no fabrication, JSON-only output instructions
</success_criteria>

<output>
After completion, create `.planning/phases/01-core-pipeline-build/01-P06-SUMMARY.md`
</output>
