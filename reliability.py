"""Local retry checks. Never evaluate formulas or learner-supplied code."""
import re
import unicodedata


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold()
                   if unicodedata.category(c) != "Cf")


def words(text):
    return re.findall(r"\w+", normalized(text))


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


def check_gain(result, previous, answer, reference):
    supplied = "improvement" in result
    evidence = result.pop("improvement", None)
    if not previous or not result["correct"] or sum(result[k] for k in RUBRIC) <= previous["score"]:
        return
    before = previous.get("evidence", "")
    truncated = previous.get("truncated", len(before) >= 200)
    if supplied:
        valid = (isinstance(evidence, str) and not feedback_placeholder(evidence)
                 and evidence in answer and evidence not in before)
    else:
        # Legacy responses have no comparison field. Require new source support.
        facts = set(content(" ".join([reference["quote"], *reference["concepts"]])))
        valid = truncated or previous["score"] == 0 or bool((set(content(answer)) - set(content(before))) & facts)
    if any(MATH.search(normalized(t)) for t in (before, answer)):
        # Ignore whitespace, retaining sign, case, exponents and operand order.
        same = re.sub(r"\s+", "", before) == re.sub(r"\s+", "", answer)
    else:
        old, new = content(before), content(answer)
        # A reversal can correct a causal relationship. Keep word order.
        same = old == new or (bool(old) and new == old * (len(new) // len(old)) and bool(new))
    if not valid or (same and not truncated):
        result.update({k: previous[k] for k in RUBRIC})
        result["missing"] = previous["missing"]
