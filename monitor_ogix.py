import hashlib
import os
import sys
import time
from datetime import datetime, timezone
import requests

# --- CONFIGURATION FROM GITHUB SECRETS ---
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SERVICE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
ALERT_WEBHOOK_URL = os.getenv("ALERT_WEBHOOK_URL", "").strip()

TARGETS = {
    "inec_home": "https://inecnigeria.org/",
    "inec_guidelines": "https://inecnigeria.org/elections/guidelines",
    "cvr_portal": "https://cvr.inecnigeria.org/",
    "vvs_lookup": "https://cvr.inecnigeria.org/vvs",
    "display_portal": "https://display.inecnigeria.org/",
    "irev_portal": "https://inecelectionresults.ng/",
}

# Build headers supporting both legacy JWT (eyJ...) and new sb_secret_ keys
SUPABASE_HEADERS = {
    "apikey": SERVICE_KEY,
    "Content-Type": "application/json",
    "Prefer": "return=minimal",
}
if SERVICE_KEY.startswith("eyJ"):
    SUPABASE_HEADERS["Authorization"] = f"Bearer {SERVICE_KEY}"


def log(msg: str):
    print(msg, flush=True)


def send_alert(message: str):
    log(f"[ALERT] {message}")
    if ALERT_WEBHOOK_URL:
        try:
            requests.post(ALERT_WEBHOOK_URL, json={"text": message}, timeout=10)
        except Exception as e:
            log(f"Webhook notification failed: {e}")


def push_telemetry_to_supabase(probe: str, endpoint: str, status: int, latency_ms: float):
    if not SUPABASE_URL or not SERVICE_KEY:
        log("ERROR: Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in environment.")
        sys.exit(1)

    url = f"{SUPABASE_URL}/rest/v1/irev_telemetry"
    payload = {
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "probe_location": probe,
        "endpoint_name": endpoint,
        "http_status": status,
        "latency_ms": latency_ms,
        "presidential_pct": 0,
        "senate_pct": 0,
        "house_pct": 0,
    }
    try:
        r = requests.post(url, json=payload, headers=SUPABASE_HEADERS, timeout=15)
        if not r.ok:
            log(f"Supabase insert failed for {endpoint} (HTTP {r.status_code}): {r.text}")
            return False
        log(f"Pushed telemetry for {endpoint}: HTTP {status} ({latency_ms} ms)")
        return True
    except Exception as e:
        log(f"Request error pushing telemetry for {endpoint}: {e}")
        return False


def check_subdomains(domain: str = "inecnigeria.org"):
    url = f"https://crt.sh/?q=%.{domain}&output=json"
    try:
        resp = requests.get(url, timeout=20)
        if resp.status_code == 200:
            entries = resp.json()
            return sorted({e["name_value"].lower().strip() for e in entries})
    except Exception as e:
        log(f"Subdomain check skipped: {e}")
    return []


def main():
    log("=== Starting OGIX INEC Telemetry Probe ===")
    headers = {"User-Agent": "OGIX-Monitor/1.0 (+https://ogix.org)"}
    probe_name = "GitHub-Runner-Cloud"
    success_count = 0

    for name, url in TARGETS.items():
        start = time.time()
        try:
            r = requests.get(url, headers=headers, timeout=20, allow_redirects=True)
            latency_ms = round((time.time() - start) * 1000, 2)
            status_code = r.status_code
            content_hash = hashlib.sha256(r.content).hexdigest()[:12]
            log(f"[{name}] HTTP {status_code} | {latency_ms}ms | SHA256:{content_hash}")
        except Exception as e:
            latency_ms = -1.0
            status_code = 0
            send_alert(f"OGIX Alert: `{name}` ({url}) unreachable — {type(e).__name__}")

        if push_telemetry_to_supabase(probe_name, name, status_code, latency_ms):
            success_count += 1

    subs = check_subdomains()
    if subs:
        log(f"Active INEC subdomains discovered ({len(subs)}): {', '.join(subs[:10])}...")

    log(f"=== Completed: {success_count}/{len(TARGETS)} endpoints logged to Supabase ===")


if __name__ == "__main__":
    main()

