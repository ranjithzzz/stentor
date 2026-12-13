"""Speech recognition on a worker thread. Audio never leaves this process."""
import queue
import threading
import time

import numpy as np

from . import MODEL, punctuate
from .segmenter import RATE, LiveTranscript
from .textproc import split_tags

TAIL = np.zeros(int(0.3 * RATE), np.float32)


class Engine(threading.Thread):
    """Callbacks run on the worker thread: ready(), failed(msg), done(id, text, secs, wait)."""

    def __init__(self, ready, failed, done, threads=4):
        super().__init__(daemon=True, name="engine")
        self._ready, self._failed, self._done = ready, failed, done
        self._threads = threads
        self._jobs = queue.Queue()
        self._cancelled = set()

    def feed(self, session, chunk):
        self._jobs.put(("audio", session, chunk))

    def finish(self, session):
        self._jobs.put(("end", session, time.perf_counter()))

    def cancel(self, session):
        self._cancelled.add(session)
        self._jobs.put(("end", session, 0.0))

    def stop(self):
        self._jobs.put(None)

    def _load(self):
        import sherpa_onnx

        missing = [
            n for n in ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
            if not (MODEL / n).exists()
        ]
        if missing:
            raise FileNotFoundError("Speech model not found. Run scripts\\setup.ps1 to download it.")
        self._rec = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(MODEL / "encoder.int8.onnx"),
            decoder=str(MODEL / "decoder.int8.onnx"),
            joiner=str(MODEL / "joiner.int8.onnx"),
            tokens=str(MODEL / "tokens.txt"),
            num_threads=self._threads,
            model_type="nemo_transducer",
        )
        self.decode(np.zeros(RATE, np.float32))
        self._punctuate = punctuate.load()

    def decode(self, audio):
        stream = self._rec.create_stream()
        stream.accept_waveform(RATE, np.concatenate([audio, TAIL]))
        self._rec.decode_stream(stream)
        return stream.result.tokens, stream.result.timestamps

    def run(self):
        try:
            self._load()
        except Exception as e:
            self._failed(str(e))
            return
        self._ready()
        live = {}
        while (job := self._jobs.get()) is not None:
            kind, session, value = job
            try:
                if kind == "audio":
                    if session in self._cancelled:
                        continue
                    take = live.setdefault(session, LiveTranscript(self.decode))
                    take.feed(value)
                    # Catch up on queued audio first, so decoding never falls behind speech.
                    if self._jobs.empty():
                        take.work()
                    continue
                take = live.pop(session, None)
                if session in self._cancelled:
                    self._cancelled.discard(session)
                    continue
                text = take.finish() if take else ""
                if self._punctuate:
                    text = punctuate.fill_gaps(split_tags(text), self._punctuate)
                secs = take.samples / RATE if take else 0.0
                self._done(session, text, secs, time.perf_counter() - value)
            except Exception as e:
                live.pop(session, None)
                if kind == "audio":
                    self._cancelled.add(session)
                self._failed(f"Transcription failed: {e}")
