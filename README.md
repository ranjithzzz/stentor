# Stentor

Voice typing for Windows. Hold a key, talk, let go, and the text lands at your cursor.

Speech recognition runs on your own PC, so there is no account, no word limit and no upload.
The name comes from the herald in the Iliad whose voice was as loud as fifty men.

## Use it

| Do this | What happens |
| --- | --- |
| Hold `Ctrl + Win`, talk, let go | Text is pasted where your cursor is |
| Tap `Ctrl + Win` twice | Keeps recording with your hands free. Press it again to finish |
| `Esc` | Cancels without pasting |
| Say "new line" or "new paragraph", with a pause either side | Adds the break |
| Say "the first thing is", "the second thing is", or "step one", "step two" | Writes a numbered list |
| Say "bullet point" before each item | Writes a bulleted list |
| Say "scratch that", with a pause either side | Removes your last sentence |

Stentor sits in the system tray. Its window has a dashboard with your transcripts, a scratchpad and charts, a dictionary for names it gets
wrong, snippets that expand from a short phrase, and settings for the talk key and microphone.

## Install

You need Windows 10 or 11, about 2 GB of disk space and [uv](https://docs.astral.sh/uv/).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

This keeps Python, the packages and the two models (513 MB) inside this folder, and adds Stentor
to the Start menu.

## How it stays fast

Stentor transcribes while you are still talking. It re-reads the open audio at each pause and
locks in a sentence once you have spoken past it, so letting go only leaves the last stretch.

Measured on a four-core laptop with no graphics card, on battery:

| Recording | Wait after letting go |
| --- | --- |
| 4 s, ending in a pause | 0.18 s until the text appeared |
| 29 s, stopped mid-speech | 1.3 s until the text appeared |

`scripts\bench.py` replays your own 16 kHz mono WAV files and prints the wait for each.

## Limits

- English only.
- It cannot paste into apps running as administrator unless Stentor is too.
- It fixes filler words, punctuation and common grammar slips. It does not rewrite sentences.

## Privacy

Audio stays in memory and is dropped after transcription. Transcripts are stored in
`data\stentor.db` on this PC. In Settings you can delete them, turn history off, or have them
deleted after 3, 7 or 30 days.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest
```

## Licence

Stentor is under the [MIT licence](LICENSE): use it, change it and share it, with no warranty. The
models and packages that setup downloads keep their own licences.

## Credits

Speech model: [NVIDIA Parakeet TDT 0.6B v2](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2)
(CC BY 4.0). Punctuation model:
[Edge-Punct-Casing](https://github.com/frankyoujian/Edge-Punct-Casing). Both run with
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx). Interface: Qt for Python.
