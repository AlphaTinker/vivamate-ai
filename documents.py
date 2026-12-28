"""Bounded study material extraction and offline recall."""
import io
import posixpath
import re
import zipfile
import zlib
from pathlib import Path

import pymupdf
from defusedxml import ElementTree as XML
from fastapi import HTTPException

MAX_UNITS = 20
UNIT_SIZE = 3500
MAX_BYTES = 5_800_000
MAX_XML = 2_000_000


def selection(spec, total, remaining):
    if not 1 <= total <= 500:
        raise HTTPException(422, "Use documents with 1–500 pages, slides or sections.")
    selected = []
    for part in (spec.strip() or f"1-{total}").split(","):
        match = re.fullmatch(r"\s*([0-9]{1,3})(?:\s*-\s*([0-9]{1,3}))?\s*", part)
        if not match:
            raise HTTPException(422, "Choose numbers or ranges such as 2, 5-8.")
        first, last = match.groups()
        start, end = int(first), int(last or first)
        if not 1 <= start <= end <= total:
            raise HTTPException(422, f"Choose ascending ranges within 1–{total}.")
        if len(selected) + end - start + 1 > remaining:
            raise HTTPException(422, "Select at most 20 pages, slides or sections across all files.")
        selected.extend(range(start, end + 1))
    if len(set(selected)) != len(selected):
        raise HTTPException(422, "Remove repeated or overlapping selections.")
    return selected


def xml_part(archive, name):
    info = archive.getinfo(name)
    if info.file_size > MAX_XML or info.compress_type not in (0, 8):
        raise ValueError
    with archive.open(info) as stream:
        data = stream.read(MAX_XML + 1)
    if len(data) > MAX_XML:
        raise ValueError
    # A small XML part can still allocate a large tree of tiny elements.
    events = XML.iterparse(io.BytesIO(data), events=("start", "end"), forbid_dtd=True)
    depth = nodes = 0
    for event, _ in events:
        if event == "start":
            nodes += 1
            depth += 1
            if nodes > 50_000 or depth > 128:
                raise ValueError
        else:
            depth -= 1
    return events.root


def slide_order(archive):
    # The numeric part filename can differ from the displayed slide order.
    rels = xml_part(archive, "ppt/_rels/presentation.xml.rels")
    targets = {}
    for rel in rels:
        if rel.get("Type", "").endswith("/slide"):
            target = posixpath.join("/ppt", rel.attrib["Target"])
            if (rel.get("TargetMode", "Internal") != "Internal"
                    or not re.fullmatch(r"/ppt/slides/slide[0-9]+\.xml", target)
                    or rel.attrib["Id"] in targets):
                raise ValueError
            targets[rel.attrib["Id"]] = target[1:]
    presentation = xml_part(archive, "ppt/presentation.xml")
    slides = []
    for slide in presentation.findall("./{*}sldIdLst/{*}sldId"):
        rid, = [v for k, v in slide.attrib.items() if k.endswith("}id")]
        slides.append(targets[rid])
    if len(set(slides)) != len(slides):
        raise ValueError
    return slides


def units(raw, suffix, spec, remaining):
    if suffix == ".pdf" and raw.startswith(b"%PDF-"):
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass or not doc.is_pdf:
                raise ValueError
            for n in selection(spec, len(doc), remaining):
                yield "Page", n, doc[n-1].get_text(sort=True)
        return
    if suffix == ".txt":
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError
    elif suffix in (".docx", ".pptx"):
        if not raw.startswith(b"PK\x03\x04") or raw.count(b"PK\x01\x02") > 1500:
            raise ValueError
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or sum(i.file_size for i in archive.infolist()) > 30_000_000:
                raise ValueError
            if suffix == ".pptx":
                slides = slide_order(archive)
                for n in selection(spec, len(slides), remaining):
                    root = xml_part(archive, slides[n-1])
                    yield "Slide", n, " ".join(t.text or "" for t in root.iterfind(".//{*}t"))
                return
            root = xml_part(archive, "word/document.xml")
            parts = []
            for node in root.iter():
                tag = node.tag.rsplit("}", 1)[-1]
                if tag == "t":
                    parts.append(node.text or "")
                elif tag in ("p", "br", "tab"):
                    parts.append("\n")
            text = "".join(parts)
    else:
        raise ValueError
    # Reflowable files have no stable physical page numbers.
    text = text.strip()
    total = (len(text) + UNIT_SIZE - 1) // UNIT_SIZE
    for n in selection(spec, total, remaining):
        yield "Section", n, text[(n-1)*UNIT_SIZE:n*UNIT_SIZE]


def extract(files, ranges=""):
    if not files:
        if ranges:
            raise HTTPException(422, "Select a file before choosing pages.")
        return {1: Path("sample.txt").read_text(encoding="utf8")}, [], {}
    specs = ranges.split(";") if ranges else [""] * len(files)
    if len(files) > 5 or len(files) != len(specs):
        raise HTTPException(422, "Choose up to five files with one selection per file.")
    pages, warnings, locations = {}, [], {}
    if len({file.filename for file in files}) != len(files):
        raise HTTPException(422, "Choose distinct filenames so citations are unambiguous.")
    budget = MAX_BYTES
    for file, spec in zip(files, specs):
        name = file.filename or ""
        if not 1 <= len(name) <= 255 or re.search(r"[/\\\x00-\x1f\x7f]", name):
            raise HTTPException(422, "Use a plain filename without paths or control characters.")
        raw = file.file.read(budget + 1)
        budget -= len(raw)
        if budget < 0 or not raw:
            raise HTTPException(422, "Choose nonempty files up to 5.8 MB combined.")
        try:
            for kind, n, text in units(raw, Path(name).suffix.lower(), spec, MAX_UNITS-len(pages)):
                key = len(pages) + 1
                locations[key] = dict(filename=name, unit=kind, page=n)
                text = " ".join(text.split())
                if not text:
                    warnings.append(f"{name} · {kind} {n} has no selectable text.")
                if len(text) > UNIT_SIZE:
                    warnings.append(f"{name} · {kind} {n} uses only the first 3,500 characters.")
                pages[key] = text[:UNIT_SIZE]
        except (ValueError, RuntimeError, zipfile.BadZipFile, XML.ParseError,
                OSError, zlib.error, EOFError, OverflowError, LookupError):
            raise HTTPException(422, f"Cannot read {name}. Use an unlocked PDF, UTF-8 TXT, DOCX or PPTX within the extraction limits.") from None
    if sum(map(len, pages.values())) < 80:
        raise HTTPException(422, "Too little selectable text. Try the sample or another selection.")
    return pages, warnings, locations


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
