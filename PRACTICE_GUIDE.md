# Practice guide (not part of the "interview" — read this first)

Two sessions: **A. UI warm-up (~30 min, untimed)** and **B. Timed mock interview (1h45)**.
Do A today, B tomorrow, so the real interview is your second run through this process.

---

## A. UI warm-up — get every click out of the way

Open the repo on GitHub → green **Code** button → **Codespaces** tab → **Create codespace on main**.
Wait for the build to finish (`postCreateCommand` installs pytest/pandas/duckdb).

Do each item once and tick it off:

**Editor & terminal**
- [ ] Open the terminal: `` Ctrl+` `` (Mac: `` Ctrl+` `` as well). Open a second terminal with the `+` icon.
- [ ] Run `python --version` and `head -3 data/raw/2026-11-30/orders.jsonl`
- [ ] Command palette: `Cmd/Ctrl+Shift+P` → type "Python: Select Interpreter"
- [ ] Quick-open a file: `Cmd/Ctrl+P` → `customers.csv`
- [ ] Split the editor (drag a tab to the right) — handy for task + code side by side
- [ ] Zoom the browser so text is readable when screen-sharing (`Cmd/Ctrl +`)

**AI assistant** (likely Copilot Chat — the real interview may use a different one; the habits transfer)
- [ ] Open the chat panel (chat icon in the sidebar / `Ctrl+Cmd+I` on Mac, `Ctrl+Alt+I` on Windows)
- [ ] Ask a question *with a file attached as context* (the paperclip / `#file` / drag the file in)
- [ ] Ask about the whole repo (e.g. `@workspace` or the equivalent)
- [ ] Inline edit: select a few lines in a file → `Cmd/Ctrl+I` → ask for a change → **review the diff** → accept / discard
- [ ] Switch chat mode (Ask vs Edit vs Agent) and notice the difference: Agent can edit many files and run commands — know how to stop it and how to undo its changes
- [ ] Paste a terminal error into chat and ask it to explain

**Running & testing**
- [ ] Create `src/hello.py`, run it from the terminal
- [ ] Create `tests/test_hello.py` with one assert, run `pytest -q`
- [ ] Run `python mock_api/server.py` in terminal 2, then in terminal 1: `curl "localhost:8000/fx-rates?date=2026-11-02"` (run it a few times — you'll see a 500/429 eventually). Stop the server with `Ctrl+C`.
- [ ] Open a `.db` file (after you create one) with the SQLite viewer extension, or `sqlite3 out.db` / `duckdb out.duckdb` in the terminal

**Git**
- [ ] Source Control panel: stage, commit with a message. (Committing at milestones in the interview is a nice signal and gives you rollback points.)

**Screen sharing**
- [ ] Share the browser *tab* in a test call (Zoom/Meet with yourself) and check the font is readable.

Delete `hello.py` / `test_hello.py` when done.

---

## B. Timed mock interview (1h45)

Set a timer. Talk out loud the whole time as if someone were listening (record yourself if you can —
it's the most useful thing to review afterwards).

**I'll play the interviewer:** while you work, send your clarifying questions to Claude in chat
("Interviewer question: ..."), and you'll get the answer an interviewer would give.

| Time | Goal |
|---|---|
| 0:00–0:10 | Read the README. **Look at the data before writing code** (`head`, `wc -l`, a quick pandas/duckdb peek). Write down questions and assumptions. Sketch stages: extract → validate → transform → load. |
| 0:10–0:30 | Thinnest end-to-end path: read orders → write *something* to `daily_revenue`. Run it. Commit. |
| 0:30–1:15 | Validation + `rejected_records`, dedup, FX, customers, `customer_summary`. Add tests for the trickiest parsing. Commit at each milestone. |
| 1:15–1:30 | Part 2: run batch 2, rerun it, confirm results don't change. |
| 1:30–1:45 | Clean up, short README "Assumptions / How to run / Next steps". Prepare your 2-minute summary. |

Part 3 only if you're ahead of schedule.

### Collaborating with the assistant — habits to practice

1. **Context first, code later.** e.g. *"Here's a sample of orders.jsonl [attach]. Before writing code, list the data quality issues you can see and propose a module layout."*
2. **One piece at a time.** *"Write only the function that parses `created_at` into a UTC datetime. Formats seen: ... Include pytest cases."*
3. **Verify out loud.** Read every diff. Say what you check: *"It used `fromisoformat` — does that handle the `Z` suffix on 3.12? Yes. And epoch milliseconds? No — fixing that."*
4. **Use it for checking, not only writing.** *"Generate edge-case rows for this validator."* / *"Review this function for ways it silently drops data."*
5. **Take over when it's faster.** If the AI goes around in circles twice, write the line yourself and explain why.
6. **Don't let it make the decisions.** "Refunded orders count as revenue?" is a question for the interviewer, not something to leave to the AI.

### Self-review after the run

- Did I look at the data before coding? How many questions did I ask?
- How long until something ran end to end? (target: < 30 min)
- Did I find most data issues, and route them to `rejected_records` instead of crashing or dropping them silently?
- Can I prove the numbers add up (e.g. input rows = valid + rejected + duplicates)?
- Does rerunning batch 2 change anything?
- How many AI suggestions did I reject or correct — and did I say why?
- Was I quiet for more than ~2 minutes at a time?

Then ask Claude to compare your output with the answer key and review your code.
