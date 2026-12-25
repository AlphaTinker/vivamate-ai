# VivaMate AI · Day 1
**Harshavardhan Irigineni · AlphaTinker · Learn a New Skill**

How well can you explain the final ACK in a TCP handshake? Practise with your own PDF or the included Computer Networks notes.

## Start on Windows

1. Extract the entire ZIP. Open the VivaMate-Day1 folder. Double-click Start.cmd. It uses uv or the Windows Python launcher with Python 3.12, creates a private virtual environment, installs requirements and runs tests on first launch. Internet is needed for initial installation. Keep the window open.
2. Browse to http://127.0.0.1:8000 if needed. Choose Offline, leave PDF empty and choose 5. Reveal each source, or upload a text PDF. Offline cards are rule-based English fill-in-the-gap exercises. They never call Sarvam or award AI scores.
3. For live AI, stop the server with Ctrl+C. In PowerShell in this folder run `notepad .env`. Set SARVAM_API_KEY after the equals sign without sharing it. Save and restart Start.cmd. Select **Sarvam 105B** explicitly. A configured key may still be invalid or out of credits.
4. Try one real question and then five. Type an answer, review the follow-up, try again and check the cited passage. Use Delete session before closing. Click /docs at http://127.0.0.1:8000/docs to inspect endpoints.
5. To verify generation alone, run `.\.venv\Scripts\python.exe verify_live.py` in PowerShell. This uses one real API request with the bundled notes. It prints questions and matching passages without storing the session permanently. Check each passage actually answers the question. Requests can cost credits.

## Manual setup if needed
Run in PowerShell inside the extracted folder. Use stable Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe launch.py
```

## How to inspect the implementation
- documents.py extracts up to 3,500 characters per page with warnings. Text PDFs only, 1–20 pages, 5 MB. No OCR.
- main.py handles POST /start, limits the quiz to 1–5 questions, verifies excerpts against page numbers and keeps the AI rubric on the server. The optional two-attempt flow stores practice data in SQLite.
- sarvam.py sends chat requests to Sarvam 105B. Experimental speech routes use Saaras and Bulbul. Voice capabilities require separate live validation. Type an answer if the browser or microphone fails.
- index.html provides the interface. Session deletion removes the database row. Refreshing can orphan a session. With the server stopped, deleting practice.db removes all local sessions.
- test_app.py and test_day1.py exercise failure and success paths without paid requests. The live model is never contacted during automated tests.

## Privacy and scope
Keep this local. No authentication, rate limiting or public deployment hardening. Sarvam mode sends extracted notes, answers and optional audio to Sarvam. Use only permitted, non-sensitive content. Never commit secrets, database files or private materials. The AI can misinterpret even a verified quotation.

## Build record
AI-assisted development on 24 December 2026, before the announced kickoff. Adapted from an earlier reference project. Added independent offline practice, PDF extraction warnings, stricter validation, Windows startup and live verification tooling. Confirm eligibility before using this code in a competition. No live AI performance or learning outcomes are claimed.
