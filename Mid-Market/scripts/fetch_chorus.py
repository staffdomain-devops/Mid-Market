import json
import os
import sys
from datetime import datetime, timedelta, timezone

import requests
from tenacity import retry, retry_if_exception

from utils import write_dlq, _is_requests_transient, REQ_RETRY_KWARGS


_req_retry = retry(retry=retry_if_exception(_is_requests_transient), **REQ_RETRY_KWARGS)


@_req_retry
def _get_transcript_raw(url, headers, params):
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp


@_req_retry
def _get_engagements_page_raw(url, headers, params):
    resp = requests.get(url, headers=headers, params=params, timeout=30)
    return resp


def search_engagements_by_account(account_name, token, cutoff_date, max_pages=20):
    if not account_name:
        return []
    account_lower = account_name.lower()
    min_date = cutoff_date.strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    url = "https://chorus.ai/v3/engagements"
    headers = {"Authorization": token}
    params = {"min_date": min_date, "limit": 100}

    for _ in range(max_pages):
        resp = _get_engagements_page_raw(url, headers, params)
        if resp.status_code in (401, 403, 404):
            print(f"  v3/engagements HTTP {resp.status_code}", file=sys.stderr)
            break
        resp.raise_for_status()
        data = resp.json()
        items = data.get("engagements") or []
        for item in items:
            eng_type = (item.get("engagement_type") or item.get("content_type") or "").lower()
            if eng_type not in ("", "meeting", "call"):
                continue
            acct = (item.get("account_name") or "").lower()
            if account_lower in acct or acct in account_lower:
                eng_id = item.get("engagement_id") or item.get("id")
                if eng_id:
                    ids.append(str(eng_id))
        continuation_key = data.get("continuation_key")
        if not continuation_key or not items:
            break
        params = {"continuation_key": continuation_key, "limit": 100}

    return ids


def fetch_transcript(conversation_id, token):
    url = f"https://chorus.ai/api/v1/conversations/{conversation_id}"
    resp = _get_transcript_raw(url, {"Authorization": token}, {"fields": "recording.utterances"})
    data = resp.json()
    utterances = (
        data.get("data", {})
        .get("attributes", {})
        .get("recording", {})
        .get("utterances", [])
    )
    dialogue = [
        {
            "speaker_name": u.get("speaker_name", ""),
            "speaker_type": u.get("speaker_type", ""),
            "text": u.get("snippet", ""),
            "start_secs": u.get("snippet_time"),
            "duration_secs": u.get("snippet_length"),
        }
        for u in (utterances if isinstance(utterances, list) else [])
    ]
    return {
        "conversation_id": conversation_id,
        "utterance_count": len(dialogue),
        "dialogue": dialogue,
    }


def main():
    chorus_token = os.environ["CHORUS_API_TOKEN"].strip()
    runner_temp = os.environ["RUNNER_TEMP"]
    out_path = os.path.join(runner_temp, "chorus_transcripts.json")

    # Read contact context for DLQ sentinel
    contact_id, contact_email, company_name = "unknown", "unknown", ""
    hubspot_ids = []
    try:
        with open(os.path.join(runner_temp, "hubspot_contact.json")) as f:
            hubspot_data = json.load(f)
        hubspot_ids = hubspot_data.get("chorus_conversation_ids", [])
        props = hubspot_data.get("contact_properties") or {}
        contact_id = props.get("hs_object_id", "unknown")
        contact_email = props.get("email", "unknown")
        company_name = props.get("company", "")
    except Exception as e:
        print(f"Warning: could not read hubspot_contact.json: {e}", file=sys.stderr)

    # DLQ sentinel
    write_dlq(contact_id, contact_email, "fetch_chorus", "Script started", retry_count=0)

    manual_ids = [
        cid.strip()
        for cid in os.environ.get("INPUT_CHORUS_IDS", "").split(",")
        if cid.strip()
    ]
    if manual_ids:
        print(f"Using manually specified Chorus IDs: {manual_ids}")

    cutoff = datetime.now(timezone.utc) - timedelta(days=365)

    account_ids = []
    if company_name:
        print(f"Searching Chorus v3/engagements by account: {company_name}")
        try:
            account_ids = search_engagements_by_account(company_name, chorus_token, cutoff)
            print(f"  Found {len(account_ids)} engagement(s) matching account")
        except Exception as e:
            print(f"  Warning: Chorus account search failed: {e}", file=sys.stderr)
    else:
        print("No company name in HubSpot contact — skipping Chorus account search", file=sys.stderr)

    seen = set()
    conversation_ids = []
    for cid in hubspot_ids + manual_ids + account_ids:
        if cid not in seen:
            seen.add(cid)
            conversation_ids.append(cid)

    if not conversation_ids:
        print("No Chorus conversation IDs found — writing empty transcript", file=sys.stderr)
        with open(out_path, "w") as f:
            json.dump([], f)
        print("chorus_transcripts.json written: 0 transcript(s)")
        return

    print(f"Fetching transcripts for {len(conversation_ids)} conversation(s)...")
    transcripts = []
    for conv_id in conversation_ids:
        try:
            transcript = fetch_transcript(conv_id, chorus_token)
            transcripts.append(transcript)
            print(f"  Fetched {conv_id}: {transcript['utterance_count']} utterances")
        except requests.exceptions.HTTPError as e:
            print(f"  Skipping {conv_id}: {e}", file=sys.stderr)
        except requests.exceptions.Timeout:
            print(f"  Warning: {conv_id} timed out — skipping", file=sys.stderr)
        except Exception as e:
            print(f"  Warning: {conv_id} error {e} — skipping", file=sys.stderr)

    with open(out_path, "w") as f:
        json.dump(transcripts, f, indent=2, default=str)

    print(f"chorus_transcripts.json written: {len(transcripts)} transcript(s)")


if __name__ == "__main__":
    main()
