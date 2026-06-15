import json
import os
import sys
from datetime import datetime, timezone

import hubspot
from hubspot.crm.contacts import SimplePublicObjectInput, ApiException
import requests as req_lib
from tenacity import retry, retry_if_exception

from utils import (
    write_dlq,
    _is_hubspot_transient,
    _is_requests_transient,
    HS_RETRY_KWARGS,
    REQ_RETRY_KWARGS,
    safe_truncate,
)


PROP_GENERATED_DATE = "sd_mm_generated_date"
PROP_SDR_NOTES = "sd_mm_sdr_notes"

EMAIL_PROPS = {
    1: ("subject_1", "email_1"),
    2: ("subject_2", "email_2"),
    3: ("subject_3", "email_3"),
    4: ("subject_4", "email_4"),
}

_hs_retry = retry(retry=retry_if_exception(_is_hubspot_transient), **HS_RETRY_KWARGS)
_req_retry = retry(retry=retry_if_exception(_is_requests_transient), **REQ_RETRY_KWARGS)


@_hs_retry
def _hs_update(client, contact_id, input_obj):
    return client.crm.contacts.basic_api.update(
        contact_id=contact_id,
        simple_public_object_input=input_obj,
    )


@_req_retry
def _hs_post_note(url, headers, payload):
    resp = req_lib.post(url, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    return resp


def h(tag, text):
    return f"<{tag}>{text}</{tag}>"


def build_note_body(output):
    generated = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    parts = []

    parts.append(
        h("h3", "Staff Domain Mid-Market Campaign") +
        f"<div>Generated {generated}</div>"
    )

    sdr = output.get("sdr_call_notes") or {}
    sdr_parts = []

    if sdr.get("quick_brief"):
        sdr_parts.append(f"<strong>Brief:</strong> {sdr['quick_brief']}")
    if sdr.get("the_hook"):
        sdr_parts.append(f"<strong>Hook:</strong> {sdr['the_hook']}")

    for call_key, label in [
        ("call_1_day7", "Call 1 (Day 7)"),
        ("call_2_day14", "Call 2 (Day 14)"),
        ("call_3_day28", "Call 3 (Day 28)"),
    ]:
        call = sdr.get(call_key)
        if not call:
            continue
        call_lines = [h("strong", label)]
        if call.get("opening_line"):
            call_lines.append(f"<em>Opening:</em> {call['opening_line']}")
        questions = call.get("diagnostic_questions") or []
        if questions:
            q_items = "".join(f"<li>{q}</li>" for q in questions)
            call_lines.append(f"<em>Questions:</em><ul>{q_items}</ul>")
        if call.get("listen_for"):
            call_lines.append(f"<em>Listen for:</em> {call['listen_for']}")
        if call.get("close"):
            call_lines.append(f"<em>Close:</em> {call['close']}")
        sdr_parts.append("<br>".join(call_lines))

    objections = sdr.get("likely_objections") or []
    if objections:
        obj_items = "".join(
            f"<li><strong>Q:</strong> {o.get('objection', '')}<br><strong>A:</strong> {o.get('response', '')}</li>"
            for o in objections
        )
        sdr_parts.append(h("strong", "Likely Objections") + f"<ul>{obj_items}</ul>")

    if sdr_parts:
        parts.append(h("h4", "SDR Call Notes") + "<br><br>".join(sdr_parts))

    # Email sequence summary
    email_lines = []
    for i in range(1, 5):
        email = output.get(f"email_{i}")
        if email and email.get("subject"):
            email_lines.append(f"<li><strong>Email {i}:</strong> {email['subject']}</li>")
    if email_lines:
        parts.append(h("h4", "Email Sequence") + f"<ul>{''.join(email_lines)}</ul>")

    return "<br><br>".join(parts)


def format_sdr_notes_text(sdr):
    if not sdr or not isinstance(sdr, dict):
        return ""
    lines = []
    if sdr.get("quick_brief"):
        lines += ["QUICK BRIEF", "----------", sdr["quick_brief"], ""]
    if sdr.get("the_hook"):
        lines += ["THE HOOK", "--------", sdr["the_hook"], ""]

    for call_key, label in [
        ("call_1_day7", "CALL 1 -- Day 7"),
        ("call_2_day14", "CALL 2 -- Day 14"),
        ("call_3_day28", "CALL 3 -- Day 28"),
    ]:
        call = sdr.get(call_key)
        if not call:
            continue
        lines += [label, "-" * len(label)]
        if call.get("opening_line"):
            lines.append(f"Opening: {call['opening_line']}")
        for q in call.get("diagnostic_questions") or []:
            lines.append(f"  * {q}")
        if call.get("listen_for"):
            lines.append(f"Listen for: {call['listen_for']}")
        if call.get("close"):
            lines.append(f"Close: {call['close']}")
        lines.append("")

    objections = sdr.get("likely_objections") or []
    if objections:
        lines += ["LIKELY OBJECTIONS", "-----------------"]
        for o in objections:
            lines.append(f"Q: {o.get('objection', '')}")
            lines.append(f"A: {o.get('response', '')}")
            lines.append("")

    return "\n".join(lines).strip()


def main():
    contact_id = os.environ["INPUT_CONTACT_ID"]
    contact_email = os.environ.get("INPUT_CONTACT_EMAIL", "unknown")
    runner_temp = os.environ["RUNNER_TEMP"]

    # DLQ sentinel
    write_dlq(contact_id, contact_email, "write_hubspot", "Script started", retry_count=0)

    with open(os.path.join(runner_temp, "campaign_output.json"), encoding="utf-8") as f:
        output = json.load(f)

    print(f"campaign_output.json loaded: keys={list(output.keys())}")

    client = hubspot.Client.create(access_token=os.environ["HUBSPOT_API_KEY"])
    headers = {"Authorization": f"Bearer {os.environ['HUBSPOT_API_KEY']}"}

    properties = {
        PROP_GENERATED_DATE: datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }

    for i, (subj_prop, body_prop) in EMAIL_PROPS.items():
        email = output.get(f"email_{i}")
        if email:
            properties[subj_prop] = safe_truncate(email.get("subject") or "", 1024)
            properties[body_prop] = safe_truncate(email.get("body") or "", 65000)

    sdr_notes_text = format_sdr_notes_text(output.get("sdr_call_notes"))
    if sdr_notes_text:
        properties[PROP_SDR_NOTES] = safe_truncate(sdr_notes_text, 65000)

    print(f"Properties to write ({len(properties)}): {list(properties.keys())}")

    try:
        _hs_update(client, contact_id, SimplePublicObjectInput(properties=properties))
        print(f"Contact {contact_id} properties updated ({len(properties)} fields)")

        try:
            note_body = build_note_body(output)
            # v3 Notes API with association typeId 202 (contact association)
            note_payload = {
                "properties": {
                    "hs_note_body": note_body,
                    "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
                },
                "associations": [
                    {
                        "to": {"id": str(contact_id)},
                        "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 202}],
                    }
                ],
            }
            note_resp = _hs_post_note(
                "https://api.hubapi.com/crm/v3/objects/notes",
                headers,
                note_payload,
            )
            note_id = note_resp.json().get("id")
            print(f"Note created: note ID {note_id}")
        except Exception as e:
            print(f"WARNING: note creation failed (properties already written): {e}", file=sys.stderr)

        print(f"Write-back complete: {len(properties)} properties + note on contact {contact_id}")

    except ApiException as exc:
        retry_count = getattr(getattr(exc, "__cause__", None), "statistics", {}).get("attempt_number", 1)
        write_dlq(contact_id, contact_email, "write_hubspot", exc, retry_count)
        raise


if __name__ == "__main__":
    main()
