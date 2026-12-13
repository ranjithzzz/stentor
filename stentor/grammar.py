"""Fixes small spoken slips that have one clear answer. It never rewords a sentence."""
import re

# "What I told you was wrong" is fine, so the pronoun has to open its clause.
CLAUSE = r"(^|[.,!?;:\n]\s*|\b(?:and|but|so|because|if|when|since|think|like)\s+)"
COMPARATIVE = (r"(better|worse|cooler|easier|faster|slower|bigger|smaller|cleaner|nicer|simpler|brighter|"
               r"darker|lighter|harder|cheaper|stronger|higher|lower|longer|shorter|smoother)")
COUNTABLE = (r"(words|things|people|options|files|images|colou?rs|designs|features|ideas|pages|"
             r"buttons|questions|problems|details|days|hours|minutes|times|apps|users|steps)")
BASE = {"went": "go", "saw": "see", "did": "do", "gave": "give", "took": "take", "came": "come",
        "made": "make", "said": "say", "knew": "know", "thought": "think", "told": "tell", "found": "find",
        "got": "get", "wrote": "write", "worked": "work", "wanted": "want", "needed": "need", "has": "have",
        "had": "have", "goes": "go", "does": "do", "works": "work", "wants": "want", "needs": "need",
        "looks": "look", "makes": "make", "gives": "give"}
VOWEL_SOUND = r"(?:[aeio]|u(?!ni|s[eiu]|r[aeiou]|t[ei]|bi|ga|k))"
NOT_VOWEL = r"(?:one|once|eu|ewe|ouija)"
# "Plan a and plan b" names a letter.
NOT_LETTER = r"(?!(?:and|are|also|into|only|over|after|under|until|even|if|is|in|on|or|as|at)\b)"
SILENT_H = r"(?:hour|honest|honou?r|heir)"

RULES = [(re.compile(pattern, re.I), fix) for pattern, fix in (
    (rf"\ba(?= {NOT_LETTER}(?:(?!{NOT_VOWEL}){VOWEL_SOUND}[a-z]{{2,}}|{SILENT_H}))", r"an"),
    (rf"\ban(?= (?:(?!{SILENT_H})[bcdgjkpqtvwyz][a-z]{{2,}}|{NOT_VOWEL}|uni[tvqfoc]|use))", r"a"),
    (rf"{CLAUSE}(we|you|they) was\b", r"\1\2 were"),
    (rf"{CLAUSE}(i|we|you|they) has\b", r"\1\2 have"),
    (r"\b(he|she|it) don't\b", r"\1 doesn't"),
    (rf"{CLAUSE}(he|she|it) have (?=(?:a|an|the|to|been|got|no|some)\b)", r"\1\2 has "),
    (r"\b(there)(?: is|'s) (?=(?:a )?(?:few|many|several|two|three|four|five|six|seven|eight|nine|ten)\b"
     r"(?! percent))", r"\1 are "),
    (r"\b(there) was (?=(?:a )?(?:few|many|several|two|three|four|five|six|seven|eight|nine|ten)\b)",
     r"\1 were "),
    (rf"\bmuch {COUNTABLE}\b", r"many \1"),
    (rf"\b(?:(much) )?more {COMPARATIVE}\b", lambda m: f"{m[1]} {m[2]}" if m[1] else m[2]),
    (r"\b(should|could|would|must|might) of\b(?! course)", r"\1 have"),
    (r"\b(rather|other) then\b", r"\1 than"),
    (rf"\b{COMPARATIVE} then (?=(?:the|this|that|these|those|my|your|me|before)\b)", r"\1 than "),
    (r"\bis need to be\b", r"needs to be"),
    (r"\bare need to be\b", r"need to be"),
    (r"\bthose stuffs?\b", r"that stuff"),
    (r"\bthese stuffs?\b", r"this stuff"),
    (r"\b(the|other|few|all|of|some|more|any|your|my) stuffs\b", r"\1 stuff"),
    (r"\b(information|feedback|advice|equipment|software|homework)s\b", r"\1"),
    (r"\b(those|these) kind of\b", r"\1 kinds of"),
)]
NEGATIVE = re.compile(
    rf"\b(did|do|does|didn't|don't|doesn't|did not|does not|do not)( always| ever| really| even| just)? "
    rf"({'|'.join(BASE)})\b", re.I)
PRONOUN = re.compile(r"\bi(?='(?:m|ve|ll|d)\b| |[,.?!]|$)")


def _keep_case(old, new):
    return new[:1].upper() + new[1:] if old[:1].isupper() else new


def _negative(match):
    helper, between, verb = match.group(1), match.group(2) or "", match.group(3).lower()
    # "What I did made sense" is fine. Only a "not" says the next verb belongs to this helper.
    if "n't" not in helper.lower() and "not" not in helper.lower():
        return match.group(0)
    return f"{helper}{between} {BASE[verb]}"


def fix(text):
    # Letters listed on purpose ("i. e.") and code stay as they are: only a lone i is a pronoun.
    text = PRONOUN.sub("I", text)
    for pattern, new in RULES:
        text = pattern.sub(lambda m: _keep_case(m[0], new(m) if callable(new) else m.expand(new)), text)
    return NEGATIVE.sub(_negative, text)
