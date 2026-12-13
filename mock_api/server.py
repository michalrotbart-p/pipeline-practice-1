#!/usr/bin/env python3
"""Flaky FX rates API for the practice exercise. Stdlib only.

GET /fx-rates?date=YYYY-MM-DD&page=N
  -> {"date": ..., "page": N, "next_page": N+1 | null, "rates": [{"currency": ..., "usd_per_unit": ...}]}
GET /fx-rates/dates -> {"dates": [...]}  (dates that have published rates)
"""
import csv
import json
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PAGE_SIZE = 2
DATA = Path(__file__).resolve().parent.parent / "data" / "raw"

RATES = {}
for f in sorted(DATA.glob("*/fx_rates.csv")):
    with open(f) as fh:
        for row in csv.DictReader(fh):
            RATES.setdefault(row["date"], []).append(
                {"currency": row["currency"], "usd_per_unit": float(row["usd_per_unit"])}
            )
for v in RATES.values():
    v.sort(key=lambda r: r["currency"])


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, headers=None):
        payload = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlparse(self.path)
        r = random.random()
        if r < 0.15:
            return self._send(500, {"error": "internal error"})
        if r < 0.25:
            return self._send(429, {"error": "rate limited"}, {"Retry-After": "1"})

        if url.path == "/fx-rates/dates":
            return self._send(200, {"dates": sorted(RATES)})
        if url.path != "/fx-rates":
            return self._send(404, {"error": "not found"})

        q = parse_qs(url.query)
        date = q.get("date", [None])[0]
        try:
            page = int(q.get("page", ["1"])[0])
        except ValueError:
            return self._send(400, {"error": "page must be an integer"})
        if date not in RATES:
            return self._send(404, {"error": f"no rates published for {date}"})
        rows = RATES[date]
        start = (page - 1) * PAGE_SIZE
        chunk = rows[start : start + PAGE_SIZE]
        nxt = page + 1 if start + PAGE_SIZE < len(rows) else None
        return self._send(200, {"date": date, "page": page, "next_page": nxt, "rates": chunk})

    def log_message(self, fmt, *args):
        print("[mock-api]", fmt % args)


if __name__ == "__main__":
    print("FX API on http://localhost:8000  (Ctrl+C to stop)")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
