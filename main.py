import io, json, sqlite3, uuid, wave
from contextlib import closing
from pathlib import Path
from documents import extract, recall
from typing import Literal
import os
from fastapi import FastAPI, HTTPException, UploadFile, Form, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError
import sarvam

app = FastAPI(title="VivaMate • local practice")
DB = "practice.db"

def database():
    db = sqlite3.connect(DB,timeout=8)
    db.execute("CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, data TEXT, version INTEGER)")
    return db

def read(sid):
    with closing(database()) as db:
        row = db.execute("SELECT data,version FROM sessions WHERE id=?", (sid,)).fetchone()
    if not row:
        raise HTTPException(404,"Session missing. Start again.")
    return json.loads(row[0]),row[1]

class Question(BaseModel):
    question: str = Field(min_length=8,max_length=450)
    page: int
    quote: str = Field(min_length=12,max_length=800)
    concepts: list[str] = Field(min_length=2,max_length=5)

class Quiz(BaseModel):
    questions: list[Question]

# Keep the wire schema simple. Validate counts, lengths and actual citations locally.
FIELDS = {"question":{"type":"string"}, "source_id":{"type":"integer"}, "concepts":{"type":"array","items":{"type":"string"}}}
QUIZ_SCHEMA = {"type":"object","additionalProperties":False,"required":["questions"],
    "properties":{"questions":{"type":"array","items":{"type":"object","properties":FIELDS,
                  "required":list(FIELDS),"additionalProperties":False}}}}

def passages_for(pages):
    """Index contiguous excerpts without changing the original page numbering."""
    import re
    sources={}
    for page,text in pages.items():
        text=" ".join(text.split())
        while len(text)>=12:
            end=len(text)
            if end>800:
                stops=[m.end() for m in re.finditer(r'[.!?] (?=\S)',text[:800]) if m.end()>=300]
                end=stops[-1] if stops else text.rfind(" ",300,800)
                if end<0:
                    end=800
            chunk=text[:end].strip()
            if len(chunk)>=12:
                sources[len(sources)+1]=(page,chunk)
            text=text[end:].lstrip()
    if not sources:
        raise HTTPException(422,"No readable passages. Use a text PDF.")
    return sources

def attach_source(row,sources):
    if not isinstance(row,dict):
        return row
    row=dict(row)
    if "source_id" in row:
        key=row.pop("source_id")
        if isinstance(key,str) and key.strip().isdecimal() and len(key)<8:
            key=int(key)
        if type(key) is not int or key not in sources:
            raise ValueError("unknown passage ID. Select an ID from the supplied passages")
        row["page"],row["quote"]=sources[key]
    # Legacy responses without IDs still require exact local citation verification.
    if "concepts" not in row and "required_concepts" in row:
        row["concepts"]=row["required_concepts"]
    return row

def parse_questions(raw,pages,count,sources):
    if isinstance(raw,dict):
        raw=raw.get("questions",raw)
    if isinstance(raw,dict) and "question" in raw:
        raw=[raw]
    if isinstance(raw,list):
        raw=[attach_source(q,sources) for q in raw]
    try:
        items=Quiz.model_validate({"questions":raw}).model_dump()["questions"]
    except ValidationError as exc:
        err=exc.errors(include_input=False)[0]
        location=".".join(map(str,err["loc"]))
        raise ValueError(f"{location} ({err['type']})") from None
    if len(items)!=count:
        raise ValueError(f"expected {count} questions, received {len(items)}")
    seen=set()
    for index,q in enumerate(items,1):
        title=" ".join(q["question"].split()).casefold()
        if len(title)<8 or title in seen:
            raise ValueError(f"question {index} is too short or repeated")
        seen.add(title)
        if any(not point.strip() for point in q["concepts"]):
            raise ValueError(f"question {index} has a blank concept")
        quote=" ".join(q["quote"].split())
        if len(quote)<12 or quote not in " ".join(pages.get(q["page"],"").split()):
            raise ValueError(f"question {index} has an unverified source passage or page")
    return items

def generate(pages,count,sample):
    sources=passages_for(pages)
    context=[{"source_id":k,"text":v[1]} for k,v in sources.items()]
    task=f"""Generate exactly {count} different short English viva questions from the supplied passages.
    Return an object with a questions array. Each question must be fully answerable from ONE passage.
    Use only keys question (8-450 characters), source_id (exact integer from that passage),
    concepts (2-5 short strings listing the required facts supported by that same passage).
    Never return page numbers or quotations.
    Prefer varied passages when possible.
    Write natural, standalone oral examination questions.
    The student cannot see the source passage.
    Never use phrases such as "according to the passage",
    "as described in the passage", "according to the text",
    or "based on the provided material".
    Ask direct subject-specific questions like a real viva examiner.
    Keep every question fully grounded in its source passage."""
    if sample:
        task+=" First ask what the final TCP ACK confirms about the server's initial sequence number."
    for attempt in range(2):
        try:
            raw=sarvam.ask(task,context,schema=QUIZ_SCHEMA if attempt==0 else None)
        except HTTPException as e:
            if attempt==0 and str(e.detail).startswith(("Malformed model","Sarvam returned 400 ","Sarvam returned 422 ")):
                task+=" Use exactly this JSON structure: "+json.dumps(QUIZ_SCHEMA)
                continue
            raise
        try:
            return parse_questions(raw,pages,count,sources)
        except ValueError as e:
            reason=str(e)
            task+=" Regenerate the full quiz. Fix this validation issue: "+reason+"."
    raise HTTPException(502,"Question generation failed after two tries: "+reason+". No session created.")

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/status")
def status():
    return {"version":"1.3","configured":bool(os.getenv("SARVAM_API_KEY","").strip())}

@app.post("/start")
def start(count:int=Form(1,ge=1,le=5), file:UploadFile|None=None,
          mode:Literal["sarvam","offline"]=Form("sarvam")):
    pages,warnings=extract(file)
    if mode=="offline":
        return {"mode":mode,"cards":recall(pages,count),"warnings":warnings,"pages":len(pages)}
    qs=generate(pages,count,file is None)
    sid = uuid.uuid4().hex
    with closing(database()) as db, db:
        db.execute("INSERT INTO sessions VALUES(?,?,0)",(sid,json.dumps(qs)))
    return {"mode":mode,"warnings":warnings,"pages":len(pages),"id":sid,"questions":[q["question"] for q in qs]}

@app.post("/listen")
def listen(file:UploadFile):
    data = file.file.read(4_000_001)
    try:
        with wave.open(io.BytesIO(data)) as w:
            if len(data)>4_000_000 or not 0.3<=w.getnframes()/w.getframerate()<=30:
                raise ValueError
    except (wave.Error,EOFError,ValueError):
        raise HTTPException(422,"Use a WAV recording between 0.3 and 30 seconds.")
    return {"text":sarvam.listen(data)}

def question(sid,i):
    qs,v = read(sid)
    if not 0<=i<len(qs):
        raise HTTPException(404,"Unknown question.")
    return qs,v,qs[i]

@app.get("/speak/{sid}/{i}")
def speak(sid:str,i:int):
    q=question(sid,i)[2]
    return Response(sarvam.speak(q["question"]),media_type="audio/wav")

class Attempt(BaseModel):
    text:str=Field(min_length=3,max_length=2500)
    attempt:int=Field(ge=1,le=2)

class Grade(BaseModel):
    correct:int=Field(ge=0,le=4)
    complete:int=Field(ge=0,le=3)
    clear:int=Field(ge=0,le=2)
    terms:int=Field(ge=0,le=1)
    missing:str
    probe:str
    hint:str
    english:str

def assess(task,data):
    # Constrain the response format and separately enforce numeric bounds locally.
    properties={name:{"type":field["type"]} for name,field in Grade.model_json_schema()["properties"].items()}
    schema={"type":"object","properties":properties,"required":list(properties),"additionalProperties":False}
    task += " Return one flat JSON object with exactly these keys: "+", ".join(properties)+". Never use null. If there is no gap, use the string None and give a deeper follow-up."
    for attempt in range(2):
        try:
            raw=sarvam.ask(task,data,schema=schema if attempt==0 else None)
        except HTTPException as exc:
            if attempt==0 and (exc.detail.startswith("Malformed model") or
                               exc.detail.startswith(("Sarvam returned 400 ", "Sarvam returned 422 "))):
                continue
            raise
        if isinstance(raw,dict):
            raw=dict(raw)
            if "missing" in raw and raw["missing"] is None:
                raw["missing"]="None"
            if isinstance(raw.get("missing"),list) and all(isinstance(i,str) for i in raw["missing"]):
                raw["missing"]=", ".join(raw["missing"]) or "None"
        try:
            grade=Grade.model_validate(raw).model_dump()
        except ValidationError as exc:
            fields={str(e["loc"][0]) if e["loc"] else "response" for e in exc.errors(include_input=False)}
            # Regenerate invalid scores once. Never clamp a score or save invalid data.
            if any(e["type"] in ("less_than_equal","greater_than_equal") for e in exc.errors()):
                task += " Use separate integer scores only. correct: 0 to 4, complete: 0 to 3, clear: 0 to 2, terms: 0 to 1. Never give a total."
        else:
            fields={k for k,v in grade.items() if isinstance(v,str) and not v.strip()}
            if not fields:
                return grade
        names=", ".join(sorted(fields))
        task += " Regenerate the complete object. Check these fields: "+names
    raise HTTPException(502,"Invalid feedback fields: "+names+". Your answer is still editable. No attempt saved.")


def is_non_answer(text):
    """Recognize explicit non-answers without rejecting partial knowledge."""
    import re
    import unicodedata

    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = normalized.replace("?", "'")
    normalized = re.sub(r"[^\w\s']", " ", normalized)
    normalized = " ".join(normalized.split())

    phrases = {
        "i don't know",
        "i dont know",
        "i do not know",
        "don't know",
        "dont know",
        "no idea",
        "i have no idea",
        "i am not sure",
        "not sure",
        "i don't remember",
        "i dont remember",
        "skip",
        "pass",
        "sorry i don't know",
        "sorry i dont know",
        "teliyadu",
        "telidu",
        "naaku teliyadu",
        "naku teliyadu",
        "naku telidu",
        "naaku telidu",
        "naaku teliyadhu",
        "naku teliyadhu",
        "???????",
        "???? ???????",
    }
    return normalized in phrases


def non_answer_feedback(q):
    return {
        "correct": 0,
        "complete": 0,
        "clear": 0,
        "terms": 0,
        "missing": "No relevant explanation provided.",
        "probe": q["question"],
        "hint": "Question lo unna main concept gurinchi alochinchandi.",
        "english": q["quote"],
    }


@app.post("/grade/{sid}/{i}")
def grade(sid:str,i:int,a:Attempt):
    qs,v,q=question(sid,i)
    history=q.setdefault("history",[])
    if (history and history[-1]["score"]==10) or a.attempt!=len(history)+1 or len(a.text.strip())<3:
        raise HTTPException(409,"Check the attempt number and answer.")
    task = """Evaluate the student's current answer against the supplied
    source passage, question and required concepts.

    Accept English, Telugu and mixed-language answers equally.
    Ignore accent, grammar, spelling, hesitation and language choice.

    GRADING RULES:
    - Evaluate technical meaning, not keyword frequency.
    - Count each distinct correct concept only once.
    - Repetition must never increase the score.
    - Do not infer facts the student did not express.
    - Unsupported or incorrect claims receive no credit.
    - If no relevant correct knowledge is demonstrated, all scores
      must be zero, including clarity and terminology.
    - Award partial credit for genuinely correct incomplete answers.
    - Accept equivalent terminology and valid paraphrases.
    - Accept any order unless the source explicitly requires an order.
    - Award full marks only for accurate and complete answers.

    RUBRIC:
    correct: technical accuracy, integer 0-4.
    complete: coverage of distinct required concepts, integer 0-3.
    clear: clarity of relevant technical explanation, integer 0-2.
    terms: correct technical terminology or equivalent, integer 0-1.

    FEEDBACK:
    missing: identify the most important missing or incorrect concept.
    probe: ask one short question targeting that gap, answerable
    entirely from the supplied source passage.
    hint: provide a short Roman-script Telugu-English clue without
    revealing the answer.
    english: provide a concise source-grounded model answer.

    Never introduce unsupported facts or unrelated follow-up topics.
    Return only the requested JSON fields."""

    if is_non_answer(a.text):
        result = non_answer_feedback(q)
    else:
        result = assess(
            task,
            dict(
                reference={k:x for k,x in q.items() if k!="history"},
                answer=a.text,
            ),
        )

    # Clarity and terminology cannot earn credit independently
    # when no technically correct knowledge is demonstrated.
    if result["correct"] == 0:
        result.update(complete=0, clear=0, terms=0)

    # Only display a verbatim excerpt. Never ask the model to reconstruct the answer.
    result["evidence"]=a.text.strip()[:200]
    result["score"]=sum(result[k] for k in ("correct","complete","clear","terms"))
    if result["score"]==10:
        result.update(missing="None",probe="",hint="")
    history.append(result)
    with closing(database()) as db, db:
        if not db.execute("UPDATE sessions SET data=?, version=version+1 WHERE id=? AND version=?",
                          (json.dumps(qs),sid,v)).rowcount:
            raise HTTPException(409,"Already updated.")
    if a.attempt==1 and result["score"]<10:
        result.pop("english")
    else:
        result.update(page=q["page"],quote=q["quote"])
    return result

@app.get("/report/{sid}")
def report(sid:str):
    return [dict(question=q["question"],scores=[h["score"] for h in q.get("history",[])],
                 revise=q["history"][-1]["missing"] if q.get("history") else "Pending") for q in read(sid)[0]]

@app.delete("/session/{sid}")
def forget(sid:str):
    with closing(database()) as db, db:
        db.execute("DELETE FROM sessions WHERE id=?",(sid,))
    return {"deleted":True}
