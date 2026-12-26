# VivaMate AI v2.0

**Multilingual AI-powered viva practice using your own course notes.**

A student might know how TCP works but struggle to explain the last ACK aloud. VivaMate asks a question in the selected viva language, accepts a spoken or typed answer, and gives the student a second chance to explain what they missed. The student can then compare their answer with a passage from their notes.

**Harshavardhan Irigineni** · [AlphaTinker](https://github.com/AlphaTinker) · Sarvam Year-End Hackathon · Learn a New Skill

## What's new in v2.0

- Question generation in 11 languages.
- Improved semantic answer evaluation.
- Question-specific grading boundaries.
- Unicode-aware detection of explicit non-answers.
- Feedback consistency validation and automatic regeneration.
- Multilingual question audio configuration.
- Source-grounded questions and retry-based practice.

## Supported question languages

| Language | Code |
| --- | --- |
| English | en-IN |
| Telugu | te-IN |
| Hindi | hi-IN |
| Tamil | ta-IN |
| Kannada | kn-IN |
| Malayalam | ml-IN |
| Bengali | bn-IN |
| Marathi | mr-IN |
| Gujarati | gu-IN |
| Punjabi | pa-IN |
| Odia | od-IN |

Question generation has been manually exercised in all
11 languages. Full grading, transcription and speech
playback validation across every language is ongoing.

## Try a one-question viva

1. Start the app using the Windows instructions below. For AI practice, configure a Sarvam key.
2. Leave the PDF field empty to use the included Computer Networks notes. Select English and start an AI session with one question.
3. Read or listen to the question about the final ACK in the TCP handshake. Try a partial answer such as “It confirms the server replied.”
4. If the answer scores below 10, read the follow-up and try again. Explain what the acknowledgement number tells the server. You can answer in English, an Indian language, or mixed speech.
5. Compare the final feedback with the quoted passage and page number. Review the session report, then delete the session.

For a quick check without an API key, use offline practice. It creates English fill-in-the-gap cards locally without AI grading or speech services. You can also try the offline endpoint in the [local API docs](http://127.0.0.1:8000/docs) by setting `mode` to `offline` in `POST /start`.

## Run locally on Windows

Install Git and Python 3.12 with the Windows Python launcher, or use Git and uv. Run in PowerShell.

```powershell
git clone https://github.com/AlphaTinker/vivamate-ai.git
Set-Location vivamate-ai
.\Start.cmd
```

On first launch, the script creates a virtual environment, installs dependencies and runs the tests. Installation requires internet access. Keep the terminal open and visit [127.0.0.1:8000](http://127.0.0.1:8000).

### Enable AI and voice

Stop the server with Ctrl+C. Open the local configuration file.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

Set `SARVAM_API_KEY` in `.env`, save it and run `.\Start.cmd` again. Keep the key out of Git and screenshots. Live requests can consume credits. The status endpoint only checks whether a key is present.

### Manual setup

If the launcher fails, run these commands from the repository root with Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe launch.py
```

## How it works

The browser interface in `index.html` calls a local FastAPI server. Uvicorn runs the server, Pydantic validates data, and SQLite stores AI sessions in `practice.db`.

1. **Read the notes.** `documents.py` uses PyMuPDF to extract selectable text. It accepts unencrypted PDFs of 1–20 pages up to 5 MB. Each page contributes up to 3,500 characters. Check extraction warnings for skipped or shortened content. Scanned images require OCR before upload.
2. **Generate questions.** `main.py` assigns IDs to passages and requests 1–5 questions. The server looks up the selected ID to supply the original excerpt and page number. This prevents the model from rewriting the quotation. It cannot guarantee that the passage answers every question.
3. **Assess the answer.** The grading prompt asks the model to accept supported Indian languages, English, transliteration and mixed-language answers equally. It evaluates the original question's scope and ignores accent, hesitation and grammar. The server sums accuracy (4), coverage (3), logical clarity (2) and terminology (1).
4. **Review and retry.** A first score below 10 unlocks a follow-up and hint. Model-generated feedback is requested in the selected language. Invalid placeholder feedback triggers regeneration. A perfect score or second attempt reveals the model answer and source. The report lists scores and remaining gaps by question.

### Sarvam integrations

`sarvam.py` handles the three API calls from the server.

| Product | Model | Role |
| --- | --- | --- |
| Sarvam 105B | `sarvam-105b` | Generates questions, evaluates answers and suggests follow-ups |
| Saaras | `saaras:v4` | Transcribes spoken answers in code-mixed mode |
| Bulbul | `bulbul:v3` | Reads questions aloud using the selected language setting |

The recording endpoint accepts WAV audio from 0.3 to 30 seconds, up to 4 MB. Allow microphone access for recording or type the answer instead.

## Verification

Run the local suite after changes. It covers PDF limits, source matching, malformed model responses, retry handling, session behaviour, non-answer detection, Unicode handling and feedback consistency.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

To check live question generation with the sample notes, run the following separately. It uses API credits.

```powershell
.\.venv\Scripts\python.exe verify_live.py
```

For an end-to-end check, play a question, record a Telugu-English answer, inspect the transcript, submit it and compare the feedback with the source. Automated tests alone do not establish transcription or grading quality.

## Privacy and limitations

Run on localhost. The app has no authentication or rate limiting. AI mode sends selected passages and answers to Sarvam. Speech features send recorded audio or question text. Use only material you are permitted to share.

SQLite retains session data, including source excerpts and portions of answers. Delete the session before refreshing or closing the page. Refreshing can leave a saved session behind. Deleting `practice.db` with the server stopped removes all local sessions.

Treat scores as practice feedback. Semantic grading remains probabilistic. The model may overrate answers, reveal missing information in a follow-up, or drift beyond the original question. Multilingual speech quality requires further live testing. Some deterministic fallback feedback is not yet localized.

## Development history and next steps

AI-assisted development began on 24 December 2026, before the hackathon kickoff, adapting an earlier reference project. The initial work included offline recall, PDF warnings, validation, Windows startup and live verification tools.

### Day 2 - Multilingual evaluation

- Improved grading of partial, irrelevant and repeated answers.
- Added explicit non-answer detection.
- Added 11 question language options.
- Manually exercised question generation in all 11 languages.
- Added feedback consistency checks and regression tests.

### Next priorities

- Complete multilingual voice and grading validation.
- Improve follow-up relevance and answer-leakage prevention.
- Localize deterministic fallback feedback.
- Prepare a secure public demonstration.
