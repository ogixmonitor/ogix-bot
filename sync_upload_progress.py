import os
from datetime import datetime, timezone
import requests
from supabase import create_client, Client

MOCK_PRES_ELECTION_ID = "6b08d40cd069b57f52b1bcfd"
IREV_API_BASE = "https://lv001-g.inecelectionresults.ng/api/v1"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://inecelectionresults.ng",
    "Referer": "https://inecelectionresults.ng/",
}


def get_supabase_client() -> Client:
    url = (
        os.environ.get("SUPABASE_URL")
        or os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
    )
    key = (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_KEY")
        or os.environ.get("SUPABASE_ANON_KEY")
    )
    if not url or not key:
        found = sorted(k for k in os.environ if "SUPABASE" in k.upper())
        raise RuntimeError(
            f"Missing Supabase credentials. Found SUPABASE env vars: {found}"
        )
    return create_client(url, key)


def sync_state_progress() -> None:
    resp = requests.get(
        f"{IREV_API_BASE}/elections/{MOCK_PRES_ELECTION_ID}/pus",
        headers=HEADERS,
        timeout=25,
    )
    resp.raise_for_status()
    payload = resp.json()

    states = payload.get("data", {}).get("states", [])
    if not states:
        print("No state progress payload returned from IReV API.")
        return

    now_utc = datetime.now(timezone.utc).isoformat()
    rows = []
    for s in states:
        state_name = s.get("name", "").title()
        expected = int(s.get("pu_count") or s.get("total_pus") or 0)
        uploaded = int(s.get("uploaded_count") or s.get("submitted_pus") or 0)
        if state_name and expected > 0:
            rows.append(
                {
                    "state_name": state_name,
                    "expected_pus": expected,
                    "pres_uploaded": uploaded,
                    "senate_uploaded": 0,
                    "house_uploaded": 0,
                    "updated_at": now_utc,
                }
            )

    if rows:
        client = get_supabase_client()
        client.table("irev_state_upload_progress").upsert(
            rows, on_conflict="state_name"
        ).execute()
        print(f"Synced live IReV upload progress for {len(rows)} states.")


if __name__ == "__main__":
    sync_state_progress()
