import json
import os
import re
import sys
import traceback
from datetime import datetime, timezone

import hubspot
from hubspot.crm.contacts import ApiException
from bs4 import BeautifulSoup
import requests as req_lib
from tenacity import retry, retry_if_exception

from utils import (
    write_dlq,
    _is_hubspot_transient,
    _is_requests_transient,
    HS_RETRY_KWARGS,
    REQ_RETRY_KWARGS,
)


CHORUS_ID_RE = re.compile(r"chorus\.ai/meeting/([A-F0-9]{32})", re.IGNORECASE)

_hs_retry = retry(retry=retry_if_exception(_is_hubspot_transient), **HS_RETRY_KWARGS)
_req_retry = retry(retry=retry_if_exception(_is_requests_transient), **REQ_RETRY_KWARGS)


@_hs_retry
def _get_contact(client, contact_id, properties):
    return client.crm.contacts.basic_api.get_by_id(contact_id, properties=properties)


@_hs_retry
def _get_associations(client, contact_id, from_obj, to_obj, to_type):
    return client.crm.associations.v4.basic_api.get_all(from_obj, contact_id, to_obj)


@_hs_retry
def _get_deal(client, deal_id, properties):
    return client.crm.deals.basic_api.get_by_id(deal_id, properties=properties)


@_hs_retry
def _get_owner(client, owner_id):
    return client.crm.owners.owners_api.get_by_id(owner_id=int(owner_id), id_property="id")


@_hs_retry
def _batch_read_meetings(client, batch_input):
    return client.crm.objects.meetings.batch_api.read(batch_input)


@_req_retry
def _get_engagements_page(headers, contact_id, params):
    url = f"https://api.hubapi.com/engagements/v1/engagements/associated/CONTACT/{contact_id}/paged"
    resp = req_lib.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp


def strip_html(html_text):
    if not html_text:
        return ""
    try:
        return BeautifulSoup(html_text, "html.parser").get_text(separator=" ", strip=True)
    except Exception:
        return re.sub(r"<[^>]+>", " ", html_text).strip()


def fetch_engagements(contact_id, headers):
    email_history = []
    meeting_engagements = []
    call_history = []
    chorus_ids_seen = set()
    offset = 0
    has_more = True

    while has_more:
        resp = _get_engagements_page(headers, contact_id, {"limit": 100, "offset": offset})
        data = resp.json()

        for item in data.get("results", []):
            eng = item.get("engagement", {})
            meta = item.get("metadata", {})
            eng_type = eng.get("type")
            created_at = datetime.fromtimestamp(eng.get("createdAt", 0) / 1000, tz=timezone.utc)

            if eng_type in ("EMAIL", "INCOMING_EMAIL"):
                body_html = meta.get("html") or meta.get("body") or meta.get("text") or ""
                email_history.append({
                    "subject": meta.get("subject", ""),
                    "body_text": strip_html(body_html),
                    "direction": meta.get("direction", ""),
                    "timestamp": created_at.isoformat(),
                })

            elif eng_type == "MEETING":
                notes_raw = meta.get("body") or meta.get("description") or ""
                for chorus_id in CHORUS_ID_RE.findall(notes_raw):
                    chorus_ids_seen.add(chorus_id.upper())
                attendees = meta.get("attendees") or []
                start_time = meta.get("startTime")
                meeting_date = (
                    datetime.fromtimestamp(start_time / 1000, tz=timezone.utc).isoformat()
                    if start_time else created_at.isoformat()
                )
                duration_ms = meta.get("durationMilliseconds") or 0
                meeting_engagements.append({
                    "meeting_date": meeting_date,
                    "attendees_ours": [a for a in attendees if isinstance(a, str) and "staffdomain.com.au" in a],
                    "attendees_theirs": [a for a in attendees if isinstance(a, str) and "staffdomain.com.au" not in a],
                    "notes": strip_html(notes_raw),
                    "internal_notes": strip_html(meta.get("internalMeetingNotes") or ""),
                    "duration_minutes": round(duration_ms / 60000) if duration_ms else None,
                })

            elif eng_type in ("CALL", "INCOMING_CALL"):
                notes_raw = meta.get("body") or meta.get("text") or ""
                duration_ms = meta.get("durationMilliseconds") or 0
                call_history.append({
                    "timestamp": created_at.isoformat(),
                    "notes": strip_html(notes_raw),
                    "disposition": meta.get("disposition", ""),
                    "duration_minutes": round(duration_ms / 60000) if duration_ms else None,
                })

        has_more = data.get("hasMore", False)
        offset = data.get("offset", offset + 100)

    return email_history, meeting_engagements, sorted(chorus_ids_seen), call_history


def fetch_crm_meetings(contact_id, client):
    crm_meetings = []
    try:
        assoc = _get_associations(client, contact_id, "0-1", "meetings", "0-27")
        meeting_ids = [str(r.to_object_id) for r in (assoc.results or [])]
    except Exception as e:
        print(f"  Warning: could not fetch CRM meeting associations: {e}", file=sys.stderr)
        return crm_meetings

    if not meeting_ids:
        return crm_meetings

    props = [
        "hs_meeting_title", "hs_meeting_body", "hs_internal_meeting_notes",
        "hs_meeting_start_time", "hs_meeting_outcome",
    ]
    try:
        from hubspot.crm.objects.meetings import BatchReadInputSimplePublicObjectId, SimplePublicObjectId
        batch_resp = _batch_read_meetings(
            client,
            BatchReadInputSimplePublicObjectId(
                properties=props,
                inputs=[SimplePublicObjectId(id=mid) for mid in meeting_ids],
            ),
        )
        for m in (batch_resp.results or []):
            p = m.properties or {}
            crm_meetings.append({
                "meeting_date": p.get("hs_meeting_start_time") or "",
                "notes": strip_html(p.get("hs_meeting_body") or ""),
                "internal_notes": strip_html(p.get("hs_internal_meeting_notes") or ""),
                "outcome": p.get("hs_meeting_outcome") or "",
                "source": "crm_meeting",
            })
    except Exception as e:
        print(f"  Warning: CRM meetings batch read failed: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)

    return crm_meetings


def main():
    contact_id = os.environ["INPUT_CONTACT_ID"]
    contact_email = os.environ["INPUT_CONTACT_EMAIL"]
    runner_temp = os.environ["RUNNER_TEMP"]

    # DLQ sentinel — written before any logic so a mid-run crash leaves a record
    write_dlq(contact_id, contact_email, "fetch_hubspot", "Script started", retry_count=0)

    client = hubspot.Client.create(access_token=os.environ["HUBSPOT_API_KEY"])

    try:
        contact = _get_contact(
            client,
            contact_id,
            properties=[
                "firstname", "lastname", "email", "jobtitle", "company",
                "industry", "num_employees", "city", "state", "country",
                "zip", "website", "hs_parent_company_id", "hubspot_owner_id",
            ],
        )
        contact_properties = contact.properties or {}

        def resolve_owner_firstname(owner_id):
            if not owner_id:
                return ""
            try:
                owner = _get_owner(client, owner_id)
                return owner.first_name or ""
            except Exception as e:
                print(f"  Warning: could not resolve owner {owner_id}: {e}", file=sys.stderr)
                return ""

        contact_properties["current_owner_firstname"] = resolve_owner_firstname(
            contact_properties.get("hubspot_owner_id")
        )

        headers = {"Authorization": f"Bearer {os.environ['HUBSPOT_API_KEY']}"}

        # Fetch deal stage labels for human-readable names
        stage_labels = {}
        try:
            sl_resp = req_lib.get(
                "https://api.hubapi.com/crm/v3/properties/deals/dealstage",
                headers=headers, timeout=30,
            )
            sl_resp.raise_for_status()
            stage_labels = {opt["value"]: opt["label"] for opt in sl_resp.json().get("options", [])}
        except Exception as e:
            print(f"  Warning: could not fetch deal stage labels: {e}", file=sys.stderr)

        deals = []
        try:
            resp = req_lib.get(
                f"https://api.hubapi.com/crm/v3/objects/contacts/{contact_id}/associations/deals",
                headers=headers, timeout=30,
            )
            resp.raise_for_status()
            deal_ids = [r["id"] for r in resp.json().get("results", [])]
        except Exception as e:
            print(f"  Warning: could not fetch deal associations: {e}", file=sys.stderr)
            deal_ids = []

        for did in deal_ids:
            try:
                deal = _get_deal(client, did, properties=["dealstage", "dealname", "closedate"])
                p = deal.properties or {}
                raw_stage = p.get("dealstage", "")
                deals.append({
                    "dealname": p.get("dealname", ""),
                    "dealstage": stage_labels.get(raw_stage, raw_stage),
                    "closedate": p.get("closedate", ""),
                })
            except Exception as e:
                print(f"  Warning: could not fetch deal {did}: {e}", file=sys.stderr)

        print(f"Deals: {len(deals)} fetched")

        try:
            email_history, meeting_engagements, chorus_conversation_ids, call_history = fetch_engagements(
                contact_id, headers
            )
        except Exception as e:
            print(f"Warning: could not fetch engagement history: {e}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            email_history, meeting_engagements, chorus_conversation_ids, call_history = [], [], [], []

        crm_meetings = fetch_crm_meetings(contact_id, client)
        all_meetings = meeting_engagements + crm_meetings
        print(
            f"Meetings: {len(meeting_engagements)} from engagements, "
            f"{len(crm_meetings)} from CRM objects"
        )
        print(f"Calls: {len(call_history)} from engagements")

        output = {
            "contact_properties": contact_properties,
            "deals": deals,
            "email_history": email_history,
            "meeting_engagements": all_meetings,
            "call_history": call_history,
            "chorus_conversation_ids": chorus_conversation_ids,
        }

        out_path = os.path.join(runner_temp, "hubspot_contact.json")
        with open(out_path, "w") as f:
            json.dump(output, f, indent=2, default=str)

        print(
            f"hubspot_contact.json written "
            f"({len(email_history)} emails, {len(all_meetings)} meetings, "
            f"{len(call_history)} calls, {len(chorus_conversation_ids)} chorus IDs)"
        )

    except Exception as exc:
        retry_count = getattr(getattr(exc, "__cause__", None), "statistics", {}).get("attempt_number", 1)
        write_dlq(contact_id, contact_email, "fetch_hubspot", exc, retry_count)
        raise


if __name__ == "__main__":
    main()
