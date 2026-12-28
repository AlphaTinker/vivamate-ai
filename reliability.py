"""Local retry checks. Never evaluate formulas or learner-supplied code."""
import re
import unicodedata


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold()
                   if unicodedata.category(c) != "Cf")


def words(text):
    return "".join(c if unicodedata.category(c)[0] in "LMN" else " "
                   for c in normalized(text)).split()


MATH = re.compile(r"[\d<>≤≥≠=+*/^%×÷±−√²³∑∆]|[-–]\s*\w|\b(?:plus|minus|times|divided|increment|double|half|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b")


def protect_clues(grade, raw, data):
    """Replace the whole clue set if even one field discloses a likely solution."""
    reference = data.get("reference", {})
    known = set(words(reference.get("question", "") + " " + data.get("answer", "")))
    answers = [raw.get("english"), raw.get("localized"), *reference.get("concepts", [])]
    clues = " ".join(grade[k] for k in ("missing", "probe", "hint"))
    tokens = set(words(clues)) - known
    common = set("the and for from that with this which what when how why does are have answer explain about your into they their".split())
    for answer in answers:
        if not isinstance(answer, str) or feedback_placeholder(answer):
            continue
        shared = (set(words(answer)) & tokens) - common
        if (MATH.search(normalized(answer)) or MATH.search(normalized(clues))
                or len(shared) >= 2 or any(len(w) >= 2 for w in shared)):
            grade.update(
                missing="Part of the explanation still needs work.",
                probe="How would you justify your answer step by step?",
                hint="Check what the question asks, then explain how each step leads to your conclusion.",
            )
            return


def feedback_placeholder(value):
    return normalized(value).strip() in ("", "none", "n/a", "null")


def content(text):
    # A narrow fallback for repetition and simple rewording in unstructured replies.
    ignore = set("the an a it is was are be has have been that this of by to in other words basically".split())
    aliases = dict(acknowledges="confirm", acknowledged="confirm", confirms="confirm",
                   confirmed="confirm", received="receipt", receiving="receipt",
                   manages="manage", controls="manage", handles="manage")
    return [aliases.get(w, w) for w in words(text) if w not in ignore]


RUBRIC = ("correct", "complete", "clear", "terms")


# Compare notation only. Do not execute expressions or infer algebraic equivalence.
EXPRESSION = re.compile(r"(?<!\w)([a-zA-Z]+|\d+(?:\.\d+)?)\s*([+*/^-])\s*(\d+(?:\.\d+)?)(?!\w)")
IDENTIFIER = re.compile(r"\b[A-Z]{2,}(?:-[A-Z]{2,})+\b")


def notation(text):
    text = normalized(text).translate(str.maketrans("−–×÷", "--*/"))
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def formulas(text):
    return set(EXPRESSION.findall(notation(text)))


def scoped_support(question):
    """Find a narrowly identified source sentence even for pre-upgrade quizzes."""
    quote = question.get("quote", "")
    identifiers = set(IDENTIFIER.findall(question.get("question", "")))
    candidates = [s for s in re.split(r"(?<=[.!?])\s+", quote)
                  if identifiers.intersection(IDENTIFIER.findall(s)) and formulas(s)]
    if len(candidates) == 1:
        return candidates[0]
    return question.get("support") or ""


def validate_support(question):
    quote = " ".join(question["quote"].split())
    support = " ".join((question.get("support") or "").split())
    if "support" in question and (len(support) < 12 or support not in quote):
        raise ValueError("copy the exact supporting clause from the selected passage")
    focused = scoped_support(question)
    expected = formulas(focused)
    if support and expected and formulas(support) != expected:
        raise ValueError("support must match the specific step asked about")
    if not support and focused:
        question["support"] = focused
    for concept in question["concepts"]:
        if formulas(concept) - (expected or formulas(quote)):
            raise ValueError("concept formula outside the requested step or passage")


def check_examples(grade, data, fields):
    reference = data.get("reference", {})
    expected = formulas(scoped_support(reference))
    example = formulas(grade["english"])
    if len(expected) == 1:
        explicit = any(formulas(c) == expected for c in reference.get("concepts", []))
        if (example or explicit) and example != expected:
            fields.add("english")
        # Ask for a fresh assessment, never compute a grade from a formula.
        submitted = formulas(data.get("answer", ""))
        if (example == expected and len(submitted) == 1 and submitted != expected
                and sum(grade[k] for k in RUBRIC) == 10):
            fields.add("correct")
    if "localized" in grade:
        local = grade["localized"]
        if (formulas(local) != example or
                set(re.findall(r"\d+", notation(local))) != set(re.findall(r"\d+", notation(grade["english"])))):
            grade.pop("localized")
            # A conflicting translation plus a missed correction can signal
            # that the entire evaluation was for a different step.
            prior = data.get("prior_attempt")
            if (prior and len(expected) == 1 and formulas(data["answer"]) == expected
                    and not formulas(prior["excerpt"]) & expected
                    and sum(grade[k] for k in RUBRIC) <= sum(prior["rubric"].values())):
                fields.add("localized")


def evidence_tokens(text):
    # Keep combining marks in Indic scripts and preserve mathematical signs.
    text = notation(text)
    return " ".join("".join(c if unicodedata.category(c)[0] in "LMN"
                            or c in "+-*/^=<>%" else " " for c in text).split())


def supported_change(before, answer, reference, missing):
    source = scoped_support(reference) or reference["quote"]
    new_math = formulas(answer) - formulas(before)
    if new_math & formulas(source):
        return True
    old, new = set(content(before)), set(content(answer))
    added = new - old
    if missing:
        facts = set(content(" ".join([source, *reference["concepts"]])))
        if added & (facts - set(content(reference.get("question", "")))):
            return True
    # A source written in another language may have no lexical overlap.
    # Preserve a substantive extension of the original explanation, excluding
    # simple repetition and words copied from the question.
    novel = added - set(content(reference.get("question", "")))
    if old and old <= new and len({w for w in novel if len(w) > 2}) >= 4:
        return True
    # A new multi-word source fact can be stronger than an unreliable quote.
    for fact in [source, *reference["concepts"]]:
        terms = content(fact)
        for a, b in zip(terms, terms[1:]):
            if a != b and {a, b} <= added and len(a) > 1 and len(b) > 1:
                return True
    return False


def check_gain(result, previous, answer, reference):
    evidence = result.pop("improvement", None)
    if not previous or not result["correct"] or sum(result[k] for k in RUBRIC) <= previous["score"]:
        return
    before = previous.get("evidence", "")
    truncated = previous.get("truncated", len(before) >= 200)
    if any(MATH.search(normalized(t)) for t in (before, answer)):
        same = re.sub(r"\s+", "", before) == re.sub(r"\s+", "", answer)
    else:
        old, new = content(before), content(answer)
        same = old == new or (bool(old) and new == old * (len(new) // len(old)) and bool(new))

    if truncated or not previous["score"]:
        return
    quoted = ""
    if isinstance(evidence, str) and not feedback_placeholder(evidence):
        quoted = evidence_tokens(evidence).replace(" ", "")
    valid = (quoted and quoted in evidence_tokens(answer).replace(" ", "")
             and quoted not in evidence_tokens(before).replace(" ", ""))
    if not same and (valid or
                     supported_change(before, answer, reference, missing=not quoted)):
        return
    result.update({k: previous[k] for k in RUBRIC})
    result["missing"] = previous["missing"]
