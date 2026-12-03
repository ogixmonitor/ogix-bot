import hashlib
import os
from datetime import datetime, timezone
from supabase import create_client, Client


def get_supabase_client() -> Client:
    url = os.environ.get("SUPABASE_URL")
    key = (
        os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
        or os.environ.get("SUPABASE_KEY")
    )
    if not url or not key:
        raise RuntimeError(
            "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY / SUPABASE_KEY in environment."
        )
    return create_client(url, key)


def record_ec8a_mirror(
    pu_code: str,
    state_name: str,
    lga_name: str,
    ward_name: str,
    election_type: str,
    raw_payload: bytes,
    irev_uploaded_at: str | None = None,
) -> None:
    client = get_supabase_client()

    now_utc = datetime.now(timezone.utc).isoformat()
    digest = hashlib.sha256(raw_payload).hexdigest()

    row = {
        "pu_code": pu_code,
        "state_name": state_name,
        "lga_name": lga_name,
        "ward_name": ward_name,
        "election_type": election_type,
        "sha256_hash": digest,
        "irev_uploaded_at": irev_uploaded_at or now_utc,
        "captured_at": now_utc,
    }

    client.table("irev_mirror_ledger").insert(row).execute()
    print(f"Indexed {pu_code} ({election_type}) -> {digest[:16]}...")


if __name__ == "__main__":
    sample_bytes = b"OGIX_TEST_FORM_EC8A_VERIFICATION_PAYLOAD"
    record_ec8a_mirror(
        pu_code="24/01/05/002",
        state_name="Lagos",
        lga_name="Agege",
        ward_name="Ward 05",
        election_type="Presidential",
        raw_payload=sample_bytes,
    )
