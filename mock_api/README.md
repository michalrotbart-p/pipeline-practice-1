# FX rates API

| Endpoint | Returns |
|---|---|
| `GET /fx-rates/dates` | `{"dates": ["2026-10-30", ...]}` — dates with published rates |
| `GET /fx-rates?date=YYYY-MM-DD&page=N` | `{"date", "page", "next_page", "rates": [{"currency", "usd_per_unit"}]}` |

- Results are paginated; follow `next_page` until it is `null`.
- Rates are not published on weekends.
- Expect `500` and `429` (with a `Retry-After` header) responses from time to time.
