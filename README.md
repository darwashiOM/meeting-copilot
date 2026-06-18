# 🎙️ Meeting Copilot

A personal AI copilot for live calls, run from your terminal.

Before a meeting it reads a project folder so it knows what you've been working on.
During the meeting you record what was just said — it transcribes the clip **on your
machine** and suggests a short, natural line you could say next, grounded in your
project files and the running conversation.

It only records when you tell it to, transcribes locally (audio never leaves your
machine), and only **shows** you the suggestion — it never sends or speaks anything.

```
heard > what's the rate limit on retries? we don't want to hammer stripe
Say:    Right now it's unbounded, but it's on my list to cap at five per minute
        per invoice — I'll get that in before launch.
```

---

## Features

- 📁 **Knows your project** — scans a local folder (`.md` + code), ranked by git
  recency, into the model's context before the call.
- 🎚️ **Push-to-record** — records only while you ask it to. Enter-toggle or hold-a-key.
- 🔒 **Local transcription** — [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
  runs on-device; your audio never goes to the cloud.
- 💬 **Short, sayable replies** — one natural line, conditioned on the project, the
  running transcript, and what was just said.
- 👀 **Display-only** — never auto-sends, never auto-speaks.

## Requirements

- **macOS** with **Python 3.11–3.13**
- An **Anthropic API key** ([console.anthropic.com](https://console.anthropic.com))
- For capturing *system* audio (what others say): a virtual loopback device such as
  [BlackHole](https://github.com/ExistentialAudio/BlackHole) — see below.

## Install

```bash
git clone https://github.com/darwashiOM/meeting-copilot.git
cd meeting-copilot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
```

## Try it in 30 seconds (no microphone)

Text mode skips audio — type what was said, get a suggestion. It runs against the
included `sample-project/`:

```bash
python copilot.py --project ./sample-project --text
```

```
heard > are we still on track for the EU launch? what's left on the webhook migration
Say:    The retry endpoint is done and idempotent, and the webhook migration onto the
        events table is in progress — that's my piece. Still outstanding: rate-limiting
        retries to five per minute, and backfilling the events table for older invoices.
```

## Use it in a real meeting

Point it at your own project folder (a local clone of your repo works best — you get
the git-recency ranking for free):

```bash
python copilot.py --project /path/to/your/project
```

Press **Enter** to start recording, **Enter** again to stop. The clip is transcribed
and a suggestion streams in. Prefer hold-to-talk? `--hold space`.

### Capturing system audio (what others say)

macOS won't let a plain CLI read another app's audio directly. The simple route is a
virtual loopback device:

1. `brew install blackhole-2ch`
2. In **Audio MIDI Setup**, create a **Multi-Output Device** (your speakers +
   BlackHole) so you still hear the call, and send the meeting app's output to it.
3. Point the copilot at BlackHole:

```bash
python copilot.py --project /path/to/project --list-devices
python copilot.py --project /path/to/project --device <blackhole-index>
```

## Options

| Flag | What it does |
|------|--------------|
| `--project PATH` | Folder to load as context (required). |
| `--text` | Type what was said instead of recording (no mic). |
| `--hold space` | Hold a key to record instead of Enter-toggle. |
| `--device N` | Input device index (use BlackHole for system audio). |
| `--list-devices` | List audio input devices and exit. |
| `--stt-model tiny.en` | Transcription size: `tiny.en` / `base.en` / `small.en`. |
| `--model claude-opus-4-8` | Use the most capable model (default is `claude-sonnet-4-6` for speed). |
| `--tone "warm, brief"` | Change the voice of the suggestion. |
| `--instruction "ask a clarifying question instead"` | Override the default ask. |
| `--session-file call.json` | Save the running transcript to a file. |

## How it works

```
project folder ──> ingest (rank by git/mtime) ──> context blob ─┐
                                                                 ├─> Claude ─> suggested line
record (Enter/hold) ──> faster-whisper (local) ──> clip text ───┤
                                  running transcript ────────────┘
```

| File | Responsibility |
|------|----------------|
| `mc/ingest.py` | Scan/rank/read the project into a bounded context blob. |
| `mc/audio.py` | Record an input device to a 16 kHz mono array. |
| `mc/transcribe.py` | Local faster-whisper speech-to-text. |
| `mc/suggest.py` | Fuse context + transcript + clip into one streamed Claude reply. |
| `mc/session.py` | The running meeting transcript. |
| `mc/cli.py` | The loop that ties it together. |

Run the ingestion check: `python tests/test_ingest.py`

## Privacy

Audio is transcribed locally and discarded after transcription. Only the resulting
**text** (project context + transcript + the latest clip) is sent to the Claude API to
generate a suggestion. Record only with the other participants' consent.

## License

MIT
