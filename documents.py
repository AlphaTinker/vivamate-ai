"""Read bounded PDF text and generate offline recall prompts without API calls."""
import re
from pathlib import Path
import pymupdf
from fastapi import HTTPException

def extract(file):
    if file is None:
        return {1:Path("sample.txt").read_text(encoding="utf8")}, []
    raw = file.file.read(5_000_001)
    if len(raw)>5_000_000 or not raw.startswith(b"%PDF"):
        raise HTTPException(422,"Choose a PDF up to 5 MB.")
    pages, warnings = {}, []
    try:
        with pymupdf.open(stream=raw,filetype="pdf") as doc:
            if doc.needs_pass or not 1<=len(doc)<=20:
                raise ValueError
            for n,page in enumerate(doc,1):
                text = " ".join(page.get_text(sort=True).split())
                if not text:
                    warnings.append(f"Page {n} has no selectable text.")
                if len(text)>3500:
                    warnings.append(f"Page {n} uses only the first 3,500 characters.")
                pages[n] = text[:3500]
    except (ValueError,RuntimeError):
        raise HTTPException(422,"Use an unlocked, valid PDF of 1–20 pages.")
    if sum(map(len,pages.values()))<80:
        raise HTTPException(422,"Too little selectable text. Try the sample or a text PDF.")
    return pages,warnings

def recall(pages,count):
    # Select terms that can be hidden in a sentence, alternating between pages.
    groups=[]
    for page,text in pages.items():
        candidates=[]
        for sentence in re.split(r'(?<=[.!?])\s+|\n+',text):
            if not 35<=len(sentence)<=360 or sentence.endswith('?'):
                continue
            # A PDF heading can be flattened into the following definition.
            definition=re.search(r"\b(?:An?|The) ([A-Za-z][\w-]*(?: [\w-]+){0,4})(?: \([A-Z0-9-]+\))? is (.{15,})$",sentence)
            if definition:
                term=definition.group(1)
                candidates.append(dict(question="Which concept is defined as "+definition.group(2).rstrip(".")+"? Explain your choice.",
                                       page=page,quote=definition.group(),term=term))
                continue
            words=re.findall(r'\b(?:[A-Z][A-Z0-9-]+|[a-zA-Z]{6,})\b',sentence)
            if not words:
                continue
            unique=[w for w in words if len(re.findall(r'\b'+re.escape(w)+r'\b',sentence,re.I))==1]
            if not unique:
                continue
            term=max(unique,key=lambda w:(w.isupper(),len(w)))
            masked=re.sub(r'\b'+re.escape(term)+r'\b','____',sentence,flags=re.I)
            candidates.append(dict(question=f"Fill the gap and explain your choice. {masked}",
                                   page=page,quote=sentence,term=term))
        if candidates:
            groups.append(candidates)
    result,seen=[],set()
    while any(groups):
        for group in groups:
            if not group: continue
            row=group.pop(0)
            if row["question"] in seen: continue
            seen.add(row["question"])
            result.append(row)
            if len(result)==count: return result
    raise HTTPException(422,"Too few distinct English sentences. Choose fewer questions or longer notes.")
