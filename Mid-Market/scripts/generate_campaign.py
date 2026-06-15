import json
import os
import re
import sys
from pathlib import Path

import anthropic
from tenacity import retry, retry_if_exception

from utils import write_dlq, _is_anthropic_transient, ANTHROPIC_RETRY_KWARGS


PROMPT_PATH = Path(__file__).parent.parent / "prompt_template.md"
MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 16384
EMAIL_BODY_CAP = 3000  # chars per email body before sending to Claude


_anthropic_retry = retry(retry=retry_if_exception(_is_anthropic_transient), **ANTHROPIC_RETRY_KWARGS)


# ---------------------------------------------------------------------------
# Structured output schema (tool use forces valid JSON matching this shape)
# ---------------------------------------------------------------------------

_EMAIL_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string"},
        "body": {"type": "string"},
    },
    "required": ["subject", "body"],
}

_CALL_SCHEMA = {
    "type": "object",
    "properties": {
        "opening_line": {"type": "string"},
        "diagnostic_questions": {"type": "array", "items": {"type": "string"}},
        "listen_for": {"type": "string"},
        "close": {"type": "string"},
    },
    "required": ["opening_line", "diagnostic_questions", "listen_for", "close"],
}

CAMPAIGN_TOOL = {
    "name": "write_campaign_output",
    "description": "Write the complete campaign output: 4 cold emails and SDR call notes.",
    "input_schema": {
        "type": "object",
        "properties": {
            "email_1": _EMAIL_SCHEMA,
            "email_2": _EMAIL_SCHEMA,
            "email_3": _EMAIL_SCHEMA,
            "email_4": _EMAIL_SCHEMA,
            "sdr_call_notes": {
                "type": "object",
                "properties": {
                    "quick_brief": {"type": "string"},
                    "the_hook": {"type": "string"},
                    "call_1_day7": _CALL_SCHEMA,
                    "call_2_day14": _CALL_SCHEMA,
                    "call_3_day28": _CALL_SCHEMA,
                    "likely_objections": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "objection": {"type": "string"},
                                "response": {"type": "string"},
                            },
                            "required": ["objection", "response"],
                        },
                    },
                },
                "required": ["quick_brief", "the_hook", "call_1_day7", "call_2_day14", "call_3_day28", "likely_objections"],
            },
        },
        "required": ["email_1", "email_2", "email_3", "email_4", "sdr_call_notes"],
    },
}


@_anthropic_retry
def _call_claude(client, system, messages):
    return client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system,
        messages=messages,
        tools=[CAMPAIGN_TOOL],
        tool_choice={"type": "tool", "name": "write_campaign_output"},
    )


# ---------------------------------------------------------------------------
# Prompt assembly
# ---------------------------------------------------------------------------

def build_activity_history(email_history, meeting_engagements, call_history, chorus_transcripts):
    sections = []

    if email_history:
        lines = ["[EMAIL THREAD]"]
        for e in email_history:
            lines.append(f"--- {e.get('timestamp', '')} | {e.get('direction', '')} | Subject: {e.get('subject', '(no subject)')} ---")
            body = (e.get("body_text") or "").strip()
            if body:
                lines.append(body[:EMAIL_BODY_CAP])
            lines.append("")
        sections.append("\n".join(lines))

    if meeting_engagements:
        lines = ["[MEETING NOTES]"]
        for m in meeting_engagements:
            duration = m.get("duration_minutes")
            lines.append(f"--- Meeting: {m.get('meeting_date', '')}{f' | {duration}min' if duration else ''} ---")
            if m.get("attendees_ours"):
                lines.append(f"SD attendees: {', '.join(m['attendees_ours'])}")
            if m.get("attendees_theirs"):
                lines.append(f"Their attendees: {', '.join(m['attendees_theirs'])}")
            if m.get("notes"):
                lines.append(f"Notes: {m['notes'].strip()}")
            if m.get("internal_notes"):
                lines.append(f"Internal notes: {m['internal_notes'].strip()}")
            if m.get("outcome"):
                lines.append(f"Outcome: {m['outcome']}")
            lines.append("")
        sections.append("\n".join(lines))

    if call_history:
        lines = ["[CALL LOG]"]
        for c in call_history:
            duration = c.get("duration_minutes")
            lines.append(f"--- {c.get('timestamp', '')} | {c.get('disposition', '')}{f' | {duration}min' if duration else ''} ---")
            notes = (c.get("notes") or "").strip()
            if notes:
                lines.append(notes[:EMAIL_BODY_CAP])
            lines.append("")
        sections.append("\n".join(lines))

    if chorus_transcripts:
        lines = ["[CALL TRANSCRIPTS]"]
        for t in chorus_transcripts:
            conv_id = t.get("conversation_id", "")
            lines.append(f"--- Conversation {conv_id} | {t.get('utterance_count', 0)} utterances ---")
            for u in t.get("dialogue", []):
                speaker = u.get("speaker_name") or u.get("speaker_type") or "Unknown"
                text = (u.get("text") or "").strip()
                if text:
                    lines.append(f"{speaker}: {text}")
            lines.append("")
        sections.append("\n".join(lines))

    return "\n\n".join(sections) if sections else "(no activity history on file)"


def substitute_tokens(template, tokens):
    def replacer(match):
        key = match.group(1)
        return str(tokens.get(key, ""))
    return re.sub(r"\{\{([^}]+)\}\}", replacer, template)


def clean_text(text):
    """Remove em/en dashes banned by the email writing guardrails."""
    if not isinstance(text, str):
        return text
    text = re.sub(r"\s*[—–]\s*", ", ", text)
    text = re.sub(r",\s*,", ",", text)
    text = re.sub(r"  +", " ", text)
    return text.strip()


def clean_emails(output):
    for i in range(1, 5):
        key = f"email_{i}"
        if key in output and isinstance(output[key], dict):
            email = output[key]
            if "subject" in email:
                email["subject"] = clean_text(email["subject"])
            if "body" in email:
                email["body"] = clean_text(email["body"])
    return output


def format_deals(deal_list):
    if not deal_list:
        return "(none)"
    lines = ["| Deal | Stage | Close date |", "|---|---|---|"]
    for d in deal_list:
        lines.append(f"| {d.get('dealname', '')} | {d.get('dealstage', '')} | {str(d.get('closedate', ''))[:10]} |")
    return "\n".join(lines)


def main():
    runner_temp = os.environ["RUNNER_TEMP"]
    contact_id = os.environ["INPUT_CONTACT_ID"]
    contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")

    # DLQ sentinel
    write_dlq(contact_id, contact_email, "generate_campaign", "Script started", retry_count=0)

    with open(os.path.join(runner_temp, "hubspot_contact.json")) as f:
        hubspot_data = json.load(f)
    with open(os.path.join(runner_temp, "chorus_transcripts.json")) as f:
        chorus_transcripts = json.load(f)
    with open(os.path.join(runner_temp, "campaign_tokens.json")) as f:
        campaign_tokens = json.load(f)

    contact_props = hubspot_data.get("contact_properties") or {}
    email_history = hubspot_data.get("email_history") or []
    meeting_engagements = hubspot_data.get("meeting_engagements") or []
    call_history = hubspot_data.get("call_history") or []
    deals = hubspot_data.get("deals") or []

    activity_history = build_activity_history(email_history, meeting_engagements, call_history, chorus_transcripts)

    tokens = {
        "contact.first_name": contact_props.get("firstname", ""),
        "contact.last_name": contact_props.get("lastname", ""),
        "contact.jobtitle": contact_props.get("jobtitle", ""),
        "contact.company": contact_props.get("company", ""),
        "contact.industry": contact_props.get("industry", ""),
        "contact.numberofemployees": contact_props.get("num_employees", ""),
        "contact.city": contact_props.get("city", ""),
        "contact.state": contact_props.get("state", ""),
        "contact.country": contact_props.get("country", ""),
        "contact.website": contact_props.get("website", ""),
        "contact.current_owner_firstname": contact_props.get("current_owner_firstname", ""),
        "crm.full_activity_history": activity_history,
        "crm.deals": format_deals(deals),
        "campaign.current_date": campaign_tokens.get("current_date", ""),
        "campaign.timing_context": campaign_tokens.get("campaign_timing_context", ""),
        "campaign.days_to_eofy": str(campaign_tokens.get("days_to_eofy", "")),
    }

    template = PROMPT_PATH.read_text(encoding="utf-8")
    prompt = substitute_tokens(template, tokens)

    print(f"Prompt assembled: {len(prompt):,} chars")
    print(f"  Contact: {tokens['contact.first_name']} {tokens['contact.last_name']} @ {tokens['contact.company']}")
    print(f"  Timing: {tokens['campaign.timing_context']} | days to EOFY: {tokens['campaign.days_to_eofy']}")
    print(f"  Activity: {len(email_history)} emails, {len(meeting_engagements)} meetings, {len(call_history)} calls, {len(chorus_transcripts)} transcripts")
    print(f"Calling {MODEL}...")

    system = (
        "You are writing sales emails in strict Australian English. "
        "NEVER use em dashes (—), en dashes (–), or hyphens as sentence separators. "
        "Use commas, colons, or full stops instead. Compound adjectives (no-lock-in, all-in) are fine. "
        "ISO 27001 only — never claim SOC 2, HIPAA, PCI DSS, or ISO 9001. "
        "Never fabricate a signal or savings figure."
    )

    try:
        # max_retries=0: tenacity handles all retries; SDK + tenacity = double retry = silent hangs
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=0)
        message = _call_claude(client, system, [{"role": "user", "content": prompt}])

        print(f"Response: stop_reason={message.stop_reason}")

        if message.stop_reason == "max_tokens":
            raise RuntimeError("Claude response truncated (max_tokens) — increase MAX_TOKENS or shorten prompt")

        tool_block = next((b for b in message.content if b.type == "tool_use"), None)
        if tool_block is None:
            raise RuntimeError(f"No tool_use block in Claude response; stop_reason={message.stop_reason}")

        output = tool_block.input  # Already a dict — no json.loads needed (structured outputs)

        required_keys = ["email_1", "email_2", "email_3", "email_4", "sdr_call_notes"]
        missing = [k for k in required_keys if k not in output]
        if missing:
            print(f"WARNING: response missing keys: {missing}", file=sys.stderr)

        output = clean_emails(output)

        out_path = os.path.join(runner_temp, "campaign_output.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

        email_count = sum(1 for k in output if re.match(r"^email_\d+$", k) and output[k])
        print(f"campaign_output.json written: {email_count} emails, sdr_call_notes={'sdr_call_notes' in output}")

    except Exception as exc:
        retry_count = getattr(getattr(exc, "__cause__", None), "statistics", {}).get("attempt_number", 1)
        write_dlq(contact_id, contact_email, "generate_campaign", exc, retry_count)
        raise


if __name__ == "__main__":
    main()
