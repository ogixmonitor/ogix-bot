import hashlib
import os
from datetime import datetime, timezone
from supabase import create_client


def record_ec8a_mirror(
    pu_code: str,
    state_name: str,
    lga_name: str,
    ward_name: str,
    election_type: str,
    raw_payload: bytes,
    irev_uploaded_at: str | None = None,
) -> None:
    client = create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SERVICE_ROLE_KEY"],
    )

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
