# VivaMate AI v2.4.1

**Multilingual AI-powered viva practice using your own course notes.**

A student might know how TCP works but struggle to explain the last ACK aloud. VivaMate asks a question in the selected viva language, accepts a spoken or typed answer, and gives the student a second chance to explain what they missed. The student can then compare their answer with a passage from their notes.

**Harshavardhan Irigineni** · [AlphaTinker](https://github.com/AlphaTinker) · Sarvam Year-End Hackathon · Learn a New Skill

## Hackathon submission and validation

- [Public application](https://vivamate-ai-51bk.onrender.com) · [Final demonstration (typed-answer workflow)](https://youtube.com/shorts/qcLQ2hy-qvo)
- Release: [v2.4.1 application revision](https://github.com/AlphaTinker/vivamate-ai/commit/cbba2fa366a02547b6fe8c1cfbcc8665d678989f) on `day3/deployment`.
- Track: Learn a New Skill. Practice with source-grounded questions, answer revision and multilingual speech support.

### Reproduce the demonstration

1. Open the public application. If the free host is asleep, allow it to start. Use only non-sensitive course notes or the included TCP sample.
2. For the AI workflow, choose one question and a language, then start the viva. If necessary, supply an authorized invitation privately. The sample shortcut starts an English question.
3. Try an incomplete answer, review the feedback, and revise with the missing technical knowledge. The retry field starts empty. For spoken input, review and correct the transcript before grading.
4. Check the rubric, example, source location and report. Delete the session when finished. If AI is unavailable, use Self-practice (no AI) to explore the upload and recall workflow.

### Recorded validation (December 29, 2026)

| Check | Evidence and limits |
| --- | --- |
| Automated regression | Developer-reported 102/102 tests passed for v2.4.1; evaluator regression fixtures use mocked responses. |
| Browser and security | Developer-reported mobile/desktop browser checks, Bandit and dependency audit passed. Browser emulation does not establish physical speech quality. |
| Live typed grading | A Telugu TCP handshake question received 2/10 for a prepared partial English answer and 10/10 for a prepared complete answer specifying server sequence y and acknowledgment x + 1. This is one scripted functional test, not evidence of learning gains. |
| Live voice | Separate Telugu-English self-tests revealed technical transcription substitutions and unchanged retry scores. Review transcripts before submission; grading can remain inconsistent. |
| User testing | Independent stranger-test completion is not established by the available self-test reports. |
| Language coverage | Eleven question-language options (English plus ten Indian languages); full end-to-end quality across all languages is not established. |

The final video demonstrates typed input, not a successful spoken-answer score improvement. These results are reported from development and self-testing, not independent certification. See Privacy and limitations below.

## What's new in v2.4.1

- **Try a sample viva** starts one English TCP question, ignoring custom settings and uploads. **Practice with my notes** expands the custom form on narrow screens and opens the file picker on desktop. Choose 1, 3 or 5 questions and a question language in the form. No answer-language selection is needed.
- Record up to 28 seconds or type. Review the transcript before submitting. Playback reuses audio in memory per question. Audio is sent once when recording stops.
- The retry editor starts empty. The first answer stays visible above it. Recording replaces the editor text. A correct point appears only when the evaluator finds a verbatim answer fragment and awards accuracy credit. After grading, the example uses the requested language when available with English as fallback. Explicit non-answers can show the original source instead.
- The report compares first and final scores, including declines. Use the missed-point self-check to practice without changing the score. Retry scores do not establish learning. Language quality, grading, relevance and indirect answer leaks need human review.
- The browser keeps only the AI session deletion handle in tab storage. Refresh ends the exercise. Delete before closing the tab. Storage restrictions or closing the tab may lose the handle. Deletion does not remove copies processed by providers.

### Choose study material

Select or drop up to **five files with distinct names, 5.8 MB combined**. Each file has its own range field. Leave it blank for all units or enter a selection like `2, 5-8`. For a 120-page PDF and a slide deck, for example, choose pages `101-110` and slides `3, 7-9`. The total must fit **20 units**. Each document can have up to 500 units. Empty units count toward the limit. At least 80 characters of readable text are required across the selection.

| Format | Citation and extraction |
| --- | --- |
| PDF | Original one-based PDF page position. Unlock first and run OCR on scans. |
| PPTX | Slide position in presentation order. Text only, excluding speaker notes and embedded media. |
| UTF-8 TXT and DOCX | One-based sections of 3,500 characters after trimming outer whitespace. DOCX uses body text. Sections may split sentences and do not represent printed pages. |

The server keeps the uploaded filename and position with each selected passage. It uses at most 3,500 characters per unit and warns about blank or shortened pages and slides. Layout, equations and diagrams may lose information. Check the excerpt after grading. Questions may cover only some selected files.

For multipart clients, repeat the `file` field and supply one `ranges` string in upload order, separated by semicolons. For example, `101-110;3,7-9` selects the material above. Omit both fields to use the sample.

### Retry checks

Identical answers after trimming outer whitespace reuse the grade without another call. SQLite stores a SHA-256 digest and the first 200 characters for comparison. The grader sees the previous excerpt and rubric on changed answers. The grader is asked to quote the improvement. The app normalizes Unicode digits, operators and spacing, then checks the learner's text for new source facts, formula corrections or an expanded explanation even if that quote is unavailable. Repetition and simple paraphrases are checked separately. The app never derives a grade from a formula match. Lower grades remain possible.

Generated questions request an exact supporting clause. The app checks it against the cited passage and checks simple formulas in required concepts and examples. Conflicting translations fall back to English. A suspected grading conflict can use the existing second validation attempt. Persistent invalid feedback leaves the answer editable. These checks cover simple expressions such as a variable plus a constant. They cannot verify all algebra, actor roles or translations.

Direct model-answer leaks trigger the existing validation retry. Suspected partial leaks, including numerical expressions, replace all three clues with general English guidance before saving. These checks can miss indirect paraphrases or suppress useful clues. They cannot establish semantic or mathematical equivalence. A long earlier answer may be truncated for comparison.

### Optional invitation for AI

For an approved supervised deployment, keep PUBLIC_DEMO=1 and set REQUIRE_INVITE=1 and DEMO_INVITE together in server environment settings before opening access. Use a password manager to generate a unique random 32-character alphanumeric invitation. Keep it separate from the Sarvam key. Share privately only with invited testers over a trusted channel. Rotate after the demo. Use HTTPS outside localhost and disable request-header logging. Never put codes in URLs, screenshots, Git or frontend configuration.

With REQUIRE_INVITE unset or 0, AI remains open when configured. Any other value enables checks. A missing code or one outside 24–128 printable ASCII characters after trimming disables invited AI. Self-practice remains public. The app sends a manually entered code in X-Invite for AI start, listen, speak and grade. Report and deletion still require the opaque session ID alone. This shared code can be copied and reused. It provides no individual allowances or guarantee against spending. Keep the existing request limits and use provider caps if available.

### Existing demo protections

- Public demo limits for uploads, concurrent requests and Sarvam calls, including retries.
- One-hour public sessions and a deletion option after refreshing the tab.
- A free Render Blueprint with automatic deployments disabled.
- A mocked public-mode smoke test and a Day 3 Stranger Test guide.

## Multilingual practice features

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
2. Leave the file field empty to use the included Computer Networks notes. Select English and start an AI session with one question.
3. Read or listen to the question about the final ACK in the TCP handshake. Try a partial answer such as “It confirms the server replied.”
4. If the answer scores below 10, read the follow-up and try again. Explain what the acknowledgement number tells the server. You can answer in English, an Indian language, or mixed speech.
5. Compare the final feedback with the quoted passage and source location. Review the session report, then delete the session.

For a quick check without an API key, choose Self-practice (no AI). The server creates English fill-in-the-gap cards without AI grading or speech services. You can also try the self-practice endpoint in the [local API docs](http://127.0.0.1:8000/docs) by setting `mode` to `offline` in `POST /start`.

## Run locally on Windows

Install Git and Python 3.12 with the Windows Python launcher, or use Git and uv. Run in PowerShell.

```powershell
git clone --branch day3/deployment https://github.com/AlphaTinker/vivamate-ai.git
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

Set `SARVAM_API_KEY` in `.env`, save it and run `.\Start.cmd` again. Keep the key out of Git and screenshots. Live requests can consume credits. Status checks configuration presence only. It cannot verify credits or connectivity.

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

1. **Read the notes.** The app serializes extraction. Office archives are read in memory without unpacking to disk or following external relationships. Limits include 1,500 archive entries, 30 MB declared expansion, 2 MB per parsed XML part, 50,000 elements and 128 nesting levels per part. DTDs and entities are rejected.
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

For an optional browser check, install Playwright in a development environment with Chrome available and run `python verify_browser.py`. The script uses headless Chrome at 360×800 and 1440×900, a temporary loopback server, synthetic microphone input and mocked Sarvam calls. Device emulation cannot verify physical microphone quality.

To check live question generation with the sample notes, run the following separately. It uses API credits.

```powershell
.\.venv\Scripts\python.exe verify_live.py
```

For an end-to-end check, play a question, record a Telugu-English answer, inspect the transcript, submit it and compare the feedback with the source. Automated tests alone do not establish transcription or grading quality.

## Day 3 Stranger Test

A first-time tester flagged the spelling of “Practise” and described the mobile screen as messy, particularly the alignment of Record answer. Desktop looked OK to them. They noticed no performance change.

For v2.3 we switched to American spelling, stacked equal-width recording and submission buttons on phones, reserved space for the timer and removed the live draft option. Android screenshots also showed competing sample buttons. Mobile now opens with one sample action and a separate button for notes and settings. The browser now sends audio only after recording stops. A follow-up on the original phone is still needed to verify the fix. No speed improvement was measured.

### Follow-up procedure

Use a fresh tab and the included sample. Ask someone unfamiliar with VivaMate for permission to record just the app window. Keep the terminal, personal files and other tabs out of the recording.

Give them one task and let them work unaided. “Try one practice viva with the sample notes and tell me what you would improve in your answer.” Observe whether they can start, answer, revise if prompted, find the source and read the report. Note any help you give. Delete the session together afterward.

For the checkpoint, record who tried it in general terms, whether they needed help, the first point of confusion or surprise, and one specific change tied to that observation. Keep the short recording private pending permission to share. A simulated run cannot establish these results.

For the final demo, rehearse one sample question with playback, a spoken partial answer, transcript review, a revision, the quoted source and the report. If speech fails, type the answer. If AI is unavailable, demonstrate Self-practice and explain that it has no AI scoring.

## Render free demo

The [Blueprint](render.yaml) targets a single free Python web service on `day3/deployment`. For v2.4.1, merge the reviewed Day 4 changes into that branch or explicitly retarget the service to the tested revision before deploying. Use this for a supervised demonstration with sample notes. Creating a Blueprint can start the first deployment. Wait for deployment approval before doing that.

1. Run the suite above with Python 3.12.13. For the isolated smoke test alone, run `.\.venv\Scripts\python.exe -m unittest -v test_public_demo`. It binds a temporary loopback port, uses a temporary SQLite file and mocks the outbound Sarvam transport. No live key is needed.
2. After approval, include the guard modules, tests, app changes and Blueprint in the approved Git revision. Check that no secrets, databases, recordings or learner documents are included. Push the reviewed branch only with permission.
3. In Render, choose **New → Blueprint**, connect `AlphaTinker/vivamate-ai`, select the approved branch and review the root `render.yaml`. If using another branch, change the service's `branch` too. Verify one **Free** instance and no paid resources. Stop if Free is unavailable. Leave automatic deploys off. Review Blueprint sync separately before future infrastructure changes.
4. Enter `SARVAM_API_KEY` only in Render's secret prompt. The Blueprint uses `sync: false`. For an existing service, set or rotate the secret in its environment settings. Use a dedicated restricted demo key and provider-side spending controls if available. A free host does not include Sarvam credits.
5. After an approved deploy, check HTTPS, `GET /status` (version 2.4.1, configuration and invitation flags), then run the sample in Self-practice. Check AI, playback and recording only with credit approval. Delete the sample session. Suspend the service or revoke the demo key when testing ends.

The build installs `requirements.txt`. Uvicorn binds to `0.0.0.0:$PORT` with one worker, a concurrency limit of 12 and a five-second idle keep-alive. Overload can produce 503 even for health probes. Render Free can spin down after 15 idle minutes. Expect a cold start. Restarts, spin-downs and redeployments can erase the ephemeral database and reset all counters.

Official references include [Blueprint fields and secrets](https://render.com/docs/blueprint-spec), [free hosting limits](https://render.com/docs/free), [Python versions](https://render.com/docs/python-version), [port binding](https://render.com/docs/web-services) and [health checks](https://render.com/docs/health-checks).

### Public-mode safeguards and limits

- Keep `PUBLIC_DEMO=1` on the host. Local mode defaults to 0 and skips request and usage limits. The invitation flag works independently. The public SQLite path is `VIVAMATE_DB=/tmp/vivamate.db`. Never point it at learner data.
- `API_DAILY_LIMIT=200` per UTC day, `API_MINUTE_LIMIT=15` per rolling minute and `API_CONCURRENT_LIMIT=3` apply globally within one process. Each outbound attempt counts, including retries, failures, playback and transcription. Zero disables calls. These count requests, not tokens, audio duration or money. Repeated calls or simultaneous submissions can spend the budget. A restart or another worker creates a fresh budget.
- The app allows 30 requests per rolling minute per observed peer, tracking up to 2,000 peers. GET requests to the homepage and health endpoint are exempt. Uvicorn ignores proxy headers, so people behind the same proxy can share a bucket. Do not trust arbitrary forwarded addresses. Verified proxy configuration or an edge limiter is needed for reliable per-user fairness.
- Public POST, PUT and PATCH requests share three slots through processing. The request body deadline is 30 seconds. The ceiling is 6,000,000 bytes including multipart overhead, or 32,000 bytes for grading. The material and WAV limits also apply. Document extraction is serialized. Compressed PDF expansion and CPU cost can still exhaust a small host.
- Cross-site browser requests with Fetch Metadata are rejected on API routes. Direct clients can still call the API. Session IDs are bearer credentials. Uvicorn access logs are disabled in the Blueprint and app responses request no caching. Hosting or upstream logs may still capture paths. Never share session URLs.
- Public sessions expire one hour after creation. Expired records are removed on the next session database access, so rows can remain physically stored while idle. Delete promptly. This is a demo without user accounts, durable quota enforcement or guaranteed secure erasure.

## Privacy and limitations

Use localhost for private testing. There are no user accounts. The optional shared invitation only gates AI requests. Both modes upload files to the app server. AI mode sends extracted text and answers to Sarvam. Speech features send recorded audio or question text. The browser requests one transcript per stopped recording. Use only material you are permitted to share.

SQLite retains session data, including filenames, source excerpts, answer digests and portions of answers. Delete the session before closing the tab. When session storage is available, the tab keeps the session ID so you can delete after a refresh. Progress cannot be resumed. Local sessions have no automatic expiry. Public sessions follow the one-hour policy above.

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
