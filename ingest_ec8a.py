import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests
from supabase import create_client, Client

MANIFEST_PATH = Path("ec8a_manifest.json")
BATCH_SIZE = 100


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


def load_artifact_bytes(entry: dict) -> bytes:
    if entry.get("file_path"):
        return Path(entry["file_path"]).read_bytes()
    if entry.get("source_url"):
        resp = requests.get(entry["source_url"], timeout=20)
        resp.raise_for_status()
        return resp.content
    raise ValueError(
        f"Entry {entry.get('pu_code')} missing 'file_path' or 'source_url'"
    )


def run_batch_ingestion(manifest_file: Path = MANIFEST_PATH) -> None:
    if not manifest_file.exists():
        print(f"No manifest found at {manifest_file}; skipping batch ingestion.")
        return

    entries = json.loads(manifest_file.read_text(encoding="utf-8"))
    if not entries:
        print("Manifest is empty; nothing to ingest.")
        return

    client = get_supabase_client()
    now_utc = datetime.now(timezone.utc).isoformat()
    prepared_rows = []

    for entry in entries:
        pu_code = entry["pu_code"]
        try:
            raw_bytes = load_artifact_bytes(entry)
            digest = hashlib.sha256(raw_bytes).hexdigest()
            prepared_rows.append(
                {
                    "pu_code": pu_code,
                    "state_name": entry["state_name"],
                    "lga_name": entry.get("lga_name", ""),
                    "ward_name": entry.get("ward_name", ""),
                    "election_type": entry.get("election_type", "Presidential"),
                    "sha256_hash": digest,
                    "irev_uploaded_at": entry.get("irev_uploaded_at") or now_utc,
                    "captured_at": now_utc,
                }
            )
            print(f"Hashed {pu_code} -> {digest[:16]}... ({len(raw_bytes)} bytes)")
        except Exception as exc:
            print(f"WARN: Failed to process {pu_code}: {exc}")

    for i in range(0, len(prepared_rows), BATCH_SIZE):
        chunk = prepared_rows[i : i + BATCH_SIZE]
        client.table("irev_mirror_ledger").upsert(
            chunk, on_conflict="pu_code,election_type"
        ).execute()
        print(f"Upserted batch of {len(chunk)} Form EC8A record(s).")


if __name__ == "__main__":
    run_batch_ingestion()
