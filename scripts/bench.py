"""Replays WAV files at speaking speed and reports the wait after the key is released."""
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stentor.engine import Engine

ready, finished, result = threading.Event(), threading.Event(), {}


def done(_id, text, secs, wait):
    result.update(text=text, secs=secs, wait=wait)
    finished.set()


t = time.perf_counter()
engine = Engine(ready.set, lambda m: sys.exit(m), done)
engine.start()
ready.wait()
print(f"model ready in {time.perf_counter() - t:.1f}s")
for n, path in enumerate(sys.argv[1:]):
    with wave.open(path) as f:
        audio = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768
    start = time.perf_counter()
    for i in range(0, len(audio), 480):
        engine.feed(n, audio[i : i + 480])
        time.sleep(max(0, start + (i + 480) / 16000 - time.perf_counter()))
    finished.clear()
    engine.finish(n)
    finished.wait()
    print(f"\n{result['secs']:.1f}s spoken, {result['wait']:.2f}s wait after release\n{result['text']}")
