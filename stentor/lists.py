"""Turns spoken steps into numbered lists, and spoken bullet points into bulleted ones."""
import re

ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
NUMBERS = "one two three four five six seven eight nine ten".split()
VALUE = {w: i + 1 for words in (ORDINALS, NUMBERS) for i, w in enumerate(words)}
VALUE.update({w + "ly": n for w, n in VALUE.items() if w in ORDINALS})
VALUE.update({str(n): n for n in range(1, 11)})
VALUE.update({f"{n}{s}": n for n, s in zip(range(1, 11), ["st", "nd", "rd"] + ["th"] * 7)})
LAST = 99
VALUE.update(dict.fromkeys(("last", "final", "finally", "lastly"), LAST))

_ordinal = "|".join(ORDINALS + [f"{n}{s}" for n, s in zip(range(1, 11), ["st", "nd", "rd"] + ["th"] * 7)])
_number = "|".join(NUMBERS + [str(n) for n in range(10, 0, -1)])
JOIN = r"(?:(?:and|so|then|but|now|okay|ok|alright|all right|also|well)\b,?\s+)*"
DO = (r"(?:\s+(?:that\s+)?(?:you|we|i|they)(?:'ve)?\s+(?:gotta|got to|have to|need to|should|must|want to|"
      r"wanna|can|will|would)\s+do|\s+to\s+do)?")
LINK = r"(?:\s*[,:]\s*|\s*(?:\bis\b|'s\b|\bwould be\b|\bor\b)[,:]?\s*(?:to\s+|that\s+)?|\s+)"
MARKER = re.compile(
    rf"\b{JOIN}(?:as\s+|for\s+)?(?:(?:the|a|my|your)\s+)?(?P<a>{_ordinal}|last|final)\s+"
    rf"(?:thing|step|point|task)\b{DO}{LINK}"
    rf"|\b{JOIN}(?:step|point)\s+(?:number\s+)?(?P<b>{_number})\b(?:\s*[,:.]\s*|\s+is\s+|\s+)"
    rf"|(?:^|(?<=[.!?,;]\s)){JOIN}(?:(?:number\s+)?(?P<c>{_number})\s*[,:.]\s*"
    rf"|(?P<d>{_ordinal})(?:\s+of\s+all)?\s*,\s*"
    rf"|(?P<e>(?:{'|'.join(ORDINALS)})ly|finally|lastly)\s*,?\s+)", re.I)
# Once a list has clearly started, people get looser: "second login with...", "and the third is...".
VERBS = ("add ask build buy call change check choose click close come copy create delete do download drag "
         "email enter fill find fix get give go install keep launch log login look make move open paste pay "
         "pick press publish put read remove rename reply restart run save scroll search select send set "
         "share show sign start stop submit switch take talk tap tell test try turn type update upload use "
         "verify visit wait watch write").split()
LOOSE = re.compile(
    rf"(?:\b{JOIN}(?:the\s+)(?P<f>{_ordinal}|last|final)(?:\s+one)?(?:\s*[,:]\s*|\s+is\s+(?:to\s+|that\s+)?|'s\s+)"
    rf"|(?<!\ba )(?<!\bthe )(?<!\bone )(?<!\bper )(?<!\bevery )(?<!\beach )(?<!\bthis )(?<!\bthat )(?<!\bmy )"
    rf"\b{JOIN}(?P<g>{_ordinal}|last)(?:ly)?\s*,?\s+(?=(?:(?:{'|'.join(VERBS)})(?!\s+(?:was|is|were|had|has)\b)|you|we|your|don't|i\s+(?:want|need))\b))", re.I)
OPENING = re.compile(rf"\b{JOIN}(?:the\s+)?first(?:ly)?\s*,?\s+(?=(?:(?:{'|'.join(VERBS)})(?!\s+(?:was|is|were|had|has)\b)|you|we|i\s+(?:want|need))\b)", re.I)
NEXT = re.compile(
    rf"\b{JOIN}(?:(?:the|my|your)\s+)?(?:next|another|other)\s+(?:point|thing|step|one)\s*(?:[,:]\s*|\s+is\s+(?:to\s+|that\s+)?)"
    rf"|(?:(?<=[.!?,;]\s)|\band\s+)(?:and\s+)?(?P<then>then|after that|next|finally)\s*,?\s+"
    rf"(?=(?:{'|'.join(VERBS)})(?!\s+(?:was|is|were|had|has)\b)\b)", re.I)
BULLET = re.compile(
    rf"(?<!\ba )(?<!\blike )(?<!\beach )(?<!\bevery )(?<!\bthis )(?<!\bthat )\b{JOIN}(?:(?:the\s+)?(?:next|another|new)\s+)?bullet(?:\s+point(?:\s+(?:number\s+)?(?:{_number}))?|\s+(?:{_number}))\b"
    rf"\s*(?:[,:.]\s*|\s+is\s+|\s+)"
    rf"|(?:^|(?<=[.!?,;:]\s)){JOIN}(?:next|another|new)\s+point\s*(?:[,:.]\s*|\s+is\s+(?:that\s+)?)", re.I)
# The marker was part of the sentence ("the first thing I saw was..."), so leave the text alone.
PART_OF_SENTENCE = re.compile(
    r"(?:was|were|are|has|had|i|you|we|they|he|she|it|to|of|about|on|in|at|that|which|when|who|and)\b", re.I)
CHATTER = re.compile(rf"{JOIN}(?:so|okay|ok|alright|all right|well|now|yeah)?[\s,.]*$", re.I)


def _value(match):
    return VALUE[next(g for g in match.groups() if g).lower()]


def _find_marks(text):
    """The markers for 1, 2, 3 and so on, in order. Loose wording counts only after a clear start."""
    start = next((m for m in MARKER.finditer(text) if _value(m) == 1), None) or OPENING.search(text)
    if not start:
        return []
    marks = [start]
    while True:
        at, want = marks[-1].end(), len(marks) + 1
        found = [m for pattern in (MARKER, LOOSE) for m in pattern.finditer(text, at)
                 if _value(m) == want or (_value(m) == LAST and want > 2)]
        found += NEXT.finditer(text, at)
        if not found:
            break
        marks.append(min(found, key=lambda m: (m.start(), -m.end())))
        if marks[-1].re is not NEXT and _value(marks[-1]) == LAST:
            break
    # "First open the app, then log in" reads fine as a sentence. Three steps are a list.
    then = any(m.re is NEXT and m.group("then") for m in marks)
    return marks if len(marks) >= (3 if then else 2) else []


def make_bullets(text):
    marks = list(BULLET.finditer(text))
    if len(marks) < 2:
        return text
    return _lay_out(text, marks, [text[m.end():n.start()].strip() for m, n in zip(marks, marks[1:])]
                    + [text[marks[-1].end():].strip()], lambda _n: "\u2022 ")


def make_list(text):
    """Return text with its spoken steps laid out, or unchanged if there are fewer than two."""
    bullets = make_bullets(text)
    if bullets != text:
        return bullets
    marks = _find_marks(text)
    if not marks:
        return text

    items = []
    for m, after in zip(marks, marks[1:] + [None]):
        item = text[m.end():after.start() if after else len(text)].strip()
        strong = m.re is MARKER and m.group("a")
        if len(item.split()) < 2 and not item.strip(" .,"):
            return text
        if strong and PART_OF_SENTENCE.match(item) and not re.search(r"[,:]\s*$|\bis\s*$", m.group(0)):
            return text
        items.append(item)
    return _lay_out(text, marks, items, lambda n: f"{n}. ")


def _lay_out(text, marks, items, bullet):
    # Only the first sentence belongs to the last step. The rest goes back to a paragraph.
    end = re.search(r"[.!?](?=\s)", items[-1])
    rest = items[-1][end.end():].strip() if end else ""
    if end:
        items[-1] = items[-1][:end.end()]
    lead = text[:marks[0].start()].strip()
    lines = []
    if lead and not CHATTER.fullmatch(lead):
        lines.append(lead if lead[-1] in ".?!:" else lead.rstrip(" ,;") + ":")
    for n, item in enumerate(items, 1):
        item = item.rstrip(" ,;")
        item = item[:1].upper() + item[1:]
        lines.append(f"{bullet(n)}{item}" + ("" if item[-1:] in ".?!" else "."))
    out = "\n".join(lines)
    return f"{out}\n\n{rest}" if rest else out
