"""Microphone capture on its own thread. The mic is open only while a dictation is running."""
import queue
import threading
import time

import numpy as np
import sounddevice as sd

from .segmenter import RATE

TAIL_SECONDS = 0.1
RECENT = 1024


def _api():
    return next(a for a in sd.query_hostapis() if a["name"] == "Windows WASAPI")


def _find(name):
    api = _api()
    for i in api["devices"]:
        d = sd.query_devices(i)
        if name and d["name"] == name and d["max_input_channels"] > 0:
            return i
    if api["default_input_device"] < 0:
        raise RuntimeError("No microphone found")
    return api["default_input_device"]


def _rescan():
    """PortAudio lists devices once at start, so newly plugged mics need it restarted."""
    sd._terminate()
    sd._initialize()


class Recorder(threading.Thread):
    """Callbacks run off the GUI thread: chunk(session, samples), stopped(session), failed(session)."""

    def __init__(self, chunk, stopped, failed):
        super().__init__(daemon=True, name="recorder")
        self._chunk, self._stopped, self._failed = chunk, stopped, failed
        self._jobs = queue.Queue()
        self._stream = None
        self.recent = np.zeros(RECENT, np.float32)

    def begin(self, session, device):
        self._jobs.put(("begin", session, device))

    def end(self, session, keep_tail=True):
        self._jobs.put(("end", session, keep_tail))

    def list_microphones(self, reply):
        self._jobs.put(("list", reply, None))

    def _open(self, session, device):
        def callback(data, _frames, _time, _status):
            mono = data[:, 0].copy()
            self.recent = np.concatenate([self.recent, mono])[-RECENT:]
            self._chunk(session, mono)

        self._stream = sd.InputStream(
            samplerate=RATE, channels=1, dtype="float32", blocksize=480, latency="low",
            device=_find(device), extra_settings=sd.WasapiSettings(auto_convert=True),
            callback=callback,
        )
        self._stream.start()

    def _close(self):
        stream, self._stream = self._stream, None
        if stream:
            stream.close()
        self.recent = np.zeros(RECENT, np.float32)

    def _begin(self, session, device):
        self._close()
        try:
            self._open(session, device)
        except Exception:
            self._close()
            _rescan()
            self._open(session, device)

    def _names(self):
        if not self._stream:
            _rescan()
        devices = [sd.query_devices(i) for i in _api()["devices"]]
        return [d["name"] for d in devices if d["max_input_channels"] > 0]

    def run(self):
        while True:
            kind, target, value = self._jobs.get()
            try:
                if kind == "begin":
                    self._begin(target, value)
                elif kind == "list":
                    target(self._names())
                else:
                    if value and self._stream:
                        time.sleep(TAIL_SECONDS)
                    self._close()
                    self._stopped(target)
            except Exception as e:
                print("recorder:", e)
                if kind == "list":
                    target([])
                else:
                    self._failed(target)
