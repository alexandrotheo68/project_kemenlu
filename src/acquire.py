"""Ambil data dagang Indonesia dari API UN Comtrade, lalu simpan ke MySQL.

Waktu (retrieved_at, logged_at) disimpan dalam UTC.
"""
import argparse
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pymysql
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
SOURCE = "UN Comtrade"
MAX_RECORDS = 100_000
PARTNERS = {"China": 156, "Japan": 392, "India": 699,
            "United States": 842, "South Korea": 410}
YEARS = range(2020, 2026)
FLOWS = {"Export": "X", "Import": "M"}

UPSERT = """
INSERT INTO trade_data (reporter, partner, hs_code, produk, year, trade_flow,
                        trade_value, source, retrieved_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE produk = VALUES(produk),
  trade_value = VALUES(trade_value), retrieved_at = VALUES(retrieved_at)
"""


class FatalError(Exception):
    """Kesalahan yang percuma dicoba lagi, misalnya API key salah."""


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def connect():
    ca = os.getenv("DB_SSL_CA")
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.getenv("DB_NAME", "trade_kemlu"),
        charset="utf8mb4",
        ssl={"ca": ca} if ca else None,
    )


def fetch(key, partner_code, year, flow_code, retries=4):
    params = {
        "reporterCode": 360, "partnerCode": partner_code, "period": year,
        "flowCode": flow_code, "cmdCode": "AG4", "partner2Code": 0,
        "customsCode": "C00", "motCode": 0, "includeDesc": "true",
        "maxRecords": MAX_RECORDS,
    }
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(URL, params=params, timeout=90,
                             headers={"Ocp-Apim-Subscription-Key": key})
            if r.status_code in (401, 403):
                raise FatalError(f"HTTP {r.status_code}: cek API key / kuota. {r.text[:200]}")
            r.raise_for_status()
            body = r.json()
            if body.get("error"):
                raise ValueError(f"API error: {body['error']}")
            if not isinstance(body.get("data"), list):
                raise ValueError("Respons tidak punya daftar 'data'")
            return body["data"]
        except (requests.RequestException, ValueError) as e:
            if attempt == retries:
                raise
            wait = 2 ** attempt
            print(f"  percobaan {attempt} gagal ({e}), tunggu {wait} detik")
            time.sleep(wait)


def transform(data, partner, year, flow):
    if len(data) >= MAX_RECORDS:
        raise ValueError("Hasil kena batas baris, data kemungkinan terpotong")
    rows, seen, skipped = [], set(), 0
    stamp = now()
    for d in data:
        code = str(d.get("cmdCode") or "")
        value = d.get("primaryValue")
        desc = d.get("cmdDesc")
        if len(code) != 4 or value is None or not desc:
            skipped += 1
            continue
        if code in seen:
            raise ValueError(f"Kode HS {code} muncul dua kali, cek filter query")
        seen.add(code)
        rows.append(("Indonesia", partner, code, desc, year, flow,
                     value, SOURCE, stamp))
    return rows, skipped


def write_log(db, run_id, partner, year, flow, status, count, message=""):
    with db.cursor() as cur:
        cur.execute(
            "INSERT INTO acquisition_log (run_id, logged_at, partner, year, "
            "trade_flow, status, row_count, message) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (run_id, now(), partner, year, flow, status, count, message[:1000]))
    db.commit()


def done_combos(db):
    """Kombinasi yang status TERAKHIRNYA sukses."""
    with db.cursor() as cur:
        cur.execute(
            "SELECT partner, year, trade_flow, status FROM acquisition_log ORDER BY id")
        latest = {(p, y, f): s for p, y, f, s in cur.fetchall()}
    return {k for k, s in latest.items() if s == "SUCCESS"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partner", choices=PARTNERS)
    ap.add_argument("--year", type=int, choices=YEARS)
    ap.add_argument("--flow", choices=FLOWS)
    ap.add_argument("--retry-failed", action="store_true",
                    help="lewati yang sudah SUCCESS, ulangi sisanya")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    key = os.environ["COMTRADE_API_KEY"]
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    db = connect()
    run_id = str(uuid.uuid4())
    skip = done_combos(db) if args.retry_failed else set()

    combos = [(p, y, f)
              for p in PARTNERS if args.partner in (None, p)
              for y in YEARS if args.year in (None, y)
              for f in FLOWS if args.flow in (None, f)
              if (p, y, f) not in skip]
    print(f"{len(combos)} kombinasi akan diambil")

    for i, (partner, year, flow) in enumerate(combos, 1):
        label = f"[{i}/{len(combos)}] {partner} {year} {flow}"
        try:
            data = fetch(key, PARTNERS[partner], year, FLOWS[flow])
            if data:
                name = f"{partner}_{year}_{flow}.json".replace(" ", "_")
                (RAW_DIR / name).write_text(json.dumps(data), encoding="utf-8")
            rows, skipped = transform(data, partner, year, flow)
            if rows:
                with db.cursor() as cur:
                    cur.executemany(UPSERT, rows)
                db.commit()
            if not data:
                status = "EMPTY"
            elif skipped or not rows:
                status = "PARTIAL"
            else:
                status = "SUCCESS"
            note = f"{skipped} baris dilewati" if skipped else ""
            write_log(db, run_id, partner, year, flow, status, len(rows), note)
            print(f"{label}: {status}, {len(rows)} baris")
        except FatalError as e:
            write_log(db, run_id, partner, year, flow, "FAILED", 0, str(e))
            raise SystemExit(f"{label}: BERHENTI. {e}")
        except Exception as e:  # satu kombinasi gagal, yang lain tetap jalan
            db.rollback()
            write_log(db, run_id, partner, year, flow, "FAILED", 0, repr(e))
            print(f"{label}: FAILED, {e}")
        time.sleep(1.2)  # batas akun gratis: 1 panggilan per detik

    db.close()


if __name__ == "__main__":
    main()
