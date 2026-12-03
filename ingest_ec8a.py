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
        os.environ["https://ztpskxpfqpeipesrssrd.supabase.co"],
        os.environ["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp0cHNreHBmcXBlaXBlc3Jzc3JkIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc5NjI1ODc4MywiZXhwIjoyMTExODM0NzgzfQ.MsS4yzEOiu6Y-IHxLsBBt-6P5q-uAFKbdaSAb1JNibk"],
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
