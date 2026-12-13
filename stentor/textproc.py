"""Turns raw recogniser output into the text that gets pasted."""
import re

from .grammar import fix
from .lists import make_list

FILLERS = re.compile(r"(?:(?<=^)|(?<=\s))(?:um+|uh+|uhm+|erm+|hmm+|mm+)\b[,.…]*\s*", re.I)
STUTTER = re.compile(r"\b(i|the|a|an|to|and|of|in|we|it|is|my|so|but)(?:,?\s+\1\b)+", re.I)
# Spoken commands count only when a pause set them apart, so "a new line of shoes" stays.
BREAK = re.compile(r"(?:^|(?<=[.,!?\n]))\s*new (line|paragraph)(?:[.,!?]+\s*|\s*$)", re.I)
SCRATCH = re.compile(r"(?:^|\s*[^.!?\n]*[.!?,]\s*)scratch that(?:[.,!?]+|\s*$)", re.I)


REPEATED = re.compile(r"\s*([.,?!])(?:\s*[.,?!])+(?=\s|$)")
SUBJECT = r"(?:i|you|we|they|he|she|it|this|that|there|these|those|anyone|anybody|someone|everyone)"
OPENER = r"^(?:(?:so|and|but|okay|ok|well|also|alright|now|yeah|hey)\b,?\s+)*"
QUESTION = re.compile(
    OPENER + r"(?:"
    rf"(?:can|could|would|will|is|are|am|was|were|does|did|has)\s+{SUBJECT}\b"
    r"|(?:do|have)\s+(?:i|you|we|they|these|those|anyone)\b"
    r"|should\s+(?:i|we|they|he|she|it|this|that)\b"
    r"|(?:what|where|when|why|who|how|which)(?:\s+(?:is|are|was|were|do|does|did|can|could|would|will|should)"
    rf"\s+{SUBJECT}\b|'s\s+(?:the|your|that|this|going|up)\b)"
    r")", re.I)
TAG = re.compile(r"(\w+),?\s+right$", re.I)
NOT_A_TAG = set("are is am was be you're that's it's all turn the to go and or just click get not "
                "they're he's she's we're i'm my your left look seems look's".split())


def split_tags(text):
    """Turn "that looks good right so we go" into "that looks good, right? So we go"."""
    def fix(match):
        if match.group(1).lower() in NOT_A_TAG:
            return match.group(0)
        return f"{match.group(1)}, right? So"
    return re.sub(r"\b([\w']+),? right,? so\b", fix, text, flags=re.I)


def _strongest(match):
    marks = re.sub(r"\s", "", match.group(0))
    return next(m for m in "?!.," if m in marks)


def _sentences(text):
    """Fix the closing mark of each sentence."""
    def fix(match):
        body, mark = match.group(1), match.group(2)
        words = len(body.split())
        tag = TAG.search(body)
        if mark != "!" and tag and words >= 4 and tag.group(1).lower() not in NOT_A_TAG:
            return f"{body[:tag.end(1)]}, right?"
        if mark in ("", ".") and words >= 3 and QUESTION.match(body):
            return body + "?"
        return body + (mark or ("." if words >= 4 and body[-1].isalnum() else ""))

    return re.sub(r"(\S(?:[^.?!\n]|[.?!](?=\S))*)([.?!]?)", fix, text)


def _capitalise(text):
    return re.sub(
        r"(^|[.!?]\s+|\n)([a-z])", lambda m: m.group(1) + m.group(2).upper(), text
    )


def _phrase(words):
    parts = r"\s+".join(re.escape(w) for w in words.split())
    return re.compile(rf"(?<!\w){parts}(?!\w)", re.I)


def clean(text, words=(), snippets=(), remove_fillers=True, lists=False, grammar=False):
    """words: (heard, written) pairs. snippets: (trigger, expansion) pairs."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""

    spoken = text.strip(" .,!?").casefold()
    for trigger, expansion in snippets:
        if spoken == trigger.strip().casefold():
            return expansion

    if remove_fillers:
        text = FILLERS.sub("", text)
        text = STUTTER.sub(r"\1", text)
    text = SCRATCH.sub("", text)
    text = BREAK.sub(lambda m: "\n" if m.group(1).lower() == "line" else "\n\n", text)
    text = re.sub(r"\s*[:;]\s*(?=[.,?!](?:\s|$))", "", text)
    text = REPEATED.sub(_strongest, text)
    text = re.sub(r" *\n *", "\n", text).strip(" ")
    if grammar:
        text = fix(text)
    text = _capitalise(_sentences(text))
    if lists:
        text = make_list(text)

    for heard, written in words:
        if (heard or written).strip():
            text = _phrase(heard or written).sub(lambda _m, w=written: w, text)
    for trigger, expansion in snippets:
        if trigger.strip():
            text = _phrase(trigger).sub(lambda _m, e=expansion: e, text)
    return text if text.strip(" .,!?") or "\n" in text else ""


def count_fillers(text):
    """How many "um"s and stutters the cleanup would drop."""
    text = re.sub(r"\s+", " ", text).strip()
    kept = FILLERS.sub("", text)
    return len(FILLERS.findall(text)) + len(kept.split()) - len(STUTTER.sub(r"\1", kept).split())


def word_count(text):
    return len(re.sub(r"^(?:\d+\.|\u2022) ", "", text, flags=re.M).split())
