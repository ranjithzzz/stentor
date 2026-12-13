"""Adds the punctuation the speech model leaves out of long, unbroken speech."""
import re

from . import ROOT

MODEL = ROOT / "models" / "punct-en"
BARE_RUN = 12
CONTEXT = 6

# A sentence cannot end on these, whatever the model suggests.
DANGLING = set(
    "a an the and or but nor to of in on at for from with by as if than because so my your our "
    "his her their its this does do did is are was were am be been will would can could should "
    "may might must have has had i we he she they who which very really just also not".split()
)
MARK = re.compile(r"[.,?!]+$")


def load():
    """Return a function that punctuates lowercase text, or None if the model is absent."""
    if not (MODEL / "model.int8.onnx").exists():
        return None
    import sherpa_onnx as s

    model = s.OnlinePunctuationModelConfig(
        cnn_bilstm=str(MODEL / "model.int8.onnx"), bpe_vocab=str(MODEL / "bpe.vocab"), num_threads=1)
    return s.OnlinePunctuation(s.OnlinePunctuationConfig(model_config=model)).add_punctuation_with_case


def fill_gaps(text, model):
    """Punctuate only runs of BARE_RUN words or more that have no marks of their own."""
    words = text.split()
    out, start = [], 0
    while start < len(words):
        end = start
        while end < len(words) and not MARK.search(words[end]):
            end += 1
        # The word that carries the closing mark belongs to the run too.
        end = min(end + 1, len(words))
        run = words[start:end]
        if len(run) >= BARE_RUN:
            run = _fill(words[max(0, start - CONTEXT):start], run, model)
        out += run
        start = end
    return " ".join(out)


def _fill(before, run, model):
    plain = [MARK.sub("", w) for w in before + run]
    guess = model(" ".join(plain).lower()).split()
    if len(guess) != len(plain):
        return run
    guess = guess[len(before):]
    out, gap = [], 0
    for i, (word, hint) in enumerate(zip(run, guess)):
        gap += 1
        last = i == len(run) - 1
        mark = (MARK.search(hint) or [""])[0][:1]
        bare = word.lower()
        ends = mark in (".", "?", "!")
        if last or not mark or MARK.search(word):
            out.append(word)
            continue
        # One- and two-word sentences inside a run are nearly always a wrong guess.
        too_short = ends and (gap < 3 or len(run) - 1 - i < 3)
        if bare in DANGLING or too_short:
            out.append(word)
            continue
        out.append(word + mark)
        gap = 0 if ends else gap
    return out
