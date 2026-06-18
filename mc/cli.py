"""Command-line entry point: load project context, then loop on push-to-record."""
from __future__ import annotations

import argparse
import os
import threading

from . import ingest
from . import suggest as suggest_mod
from .session import Session


def _matches(key, name: str) -> bool:
    from pynput import keyboard
    try:
        if isinstance(key, keyboard.Key):
            return key.name == name
        return getattr(key, "char", None) == name
    except Exception:
        return False


def _is_silent(audio) -> bool:
    import numpy as np
    if audio is None or len(audio) == 0:
        return True
    return float(np.sqrt(np.mean(audio ** 2))) < 1e-4


def _record_toggle(args, transcriber) -> str:
    """Enter to start, Enter to stop. The simple, no-permissions default."""
    from .audio import record_until

    stop = threading.Event()
    result: dict = {}

    def worker():
        result["audio"], _ = record_until(stop, device=args.device)

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    input("  ● recording... [Enter to stop] ")
    stop.set()
    t.join()

    audio = result.get("audio")
    if _is_silent(audio):
        return ""
    return transcriber.transcribe(audio)


def _record_hold(args, transcriber) -> str:
    """Hold a key to record, release to stop (needs Input Monitoring perm on macOS)."""
    from pynput import keyboard

    from .audio import record_until

    stop = threading.Event()
    pressed = threading.Event()
    result: dict = {}
    name = args.hold.lower()

    def worker():
        pressed.wait()
        result["audio"], _ = record_until(stop, device=args.device)

    def on_press(key):
        if _matches(key, name):
            pressed.set()

    def on_release(key):
        if _matches(key, name):
            stop.set()
            return False  # stop the listener

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    print(f"  hold [{name}] to talk, release to stop... ", flush=True)
    with keyboard.Listener(on_press=on_press, on_release=on_release) as listener:
        listener.join()
    if not pressed.is_set():       # released without ever registering a press
        stop.set()
    t.join()

    audio = result.get("audio")
    if _is_silent(audio):
        return ""
    return transcriber.transcribe(audio)


def _capture_clip(args, transcriber) -> str:
    if args.text:
        return input("  heard > ").strip()
    if args.hold:
        return _record_hold(args, transcriber)
    input("  [Enter to start recording] ")
    return _record_toggle(args, transcriber)


def run(args) -> int:
    import anthropic

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY

    print(f"Loading project context from: {args.project}")
    ctx = ingest.build_context(args.project)
    print(f"  {len(ctx.files)} files, ~{len(ctx.blob) // 1000}k chars of context\n")

    transcriber = None
    if not args.text:
        print(f"Loading speech model '{args.stt_model}' (first run downloads it)...")
        from .transcribe import Transcriber
        transcriber = Transcriber(args.stt_model)
        print("Ready.\n")

    session = Session()
    print("=" * 60)
    print("Meeting Copilot is running. Ctrl+C to quit.")
    if args.text:
        print("TEXT MODE — type what was just said, press Enter for a reply.")
    elif args.hold:
        print(f"Hold [{args.hold}] to record what was said, release for a reply.")
    else:
        print("Press Enter to start recording, Enter again to stop and get a reply.")
    print("=" * 60 + "\n")

    try:
        while True:
            clip = _capture_clip(args, transcriber)
            if not clip:
                print("  (nothing captured)\n")
                continue
            print(f"\n  Heard: {clip}")
            session.add("Other", clip)

            print("  Say: ", end="", flush=True)
            reply = suggest_mod.suggest(
                client,
                project_context=ctx.blob,
                transcript=session.recent_text(),
                clip=clip,
                instruction=args.instruction,
                tone=args.tone,
                model=args.model,
                on_text=lambda chunk: print(chunk, end="", flush=True),
            )
            print("\n")
            session.add("Me", reply)
            if args.session_file:
                session.save(args.session_file)
    except (KeyboardInterrupt, EOFError):
        print("\nbye.")
        return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="copilot",
        description="Personal AI meeting copilot — loads your project, suggests what to say.",
    )
    p.add_argument("--project", help="Path to the project folder to load as context.")
    p.add_argument("--list-devices", action="store_true",
                   help="List audio input devices and exit.")
    p.add_argument("--device", type=int, default=None,
                   help="Input device index (see --list-devices). Pick BlackHole for system audio.")
    p.add_argument("--text", action="store_true",
                   help="Text mode: type what was said instead of recording (no mic needed).")
    p.add_argument("--hold", metavar="KEY", default=None,
                   help="Push-to-talk: hold this key to record (e.g. 'space'). macOS needs Input Monitoring permission.")
    p.add_argument("--model", default=suggest_mod.DEFAULT_MODEL,
                   help=f"Claude model id (default: {suggest_mod.DEFAULT_MODEL}).")
    p.add_argument("--stt-model", default="base.en",
                   help="faster-whisper model size: tiny.en | base.en | small.en (default: base.en).")
    p.add_argument("--tone", default=suggest_mod.DEFAULT_TONE,
                   help="Tone for the suggested reply.")
    p.add_argument("--instruction", default=suggest_mod.DEFAULT_INSTRUCTION,
                   help="Instruction sent to Claude.")
    p.add_argument("--session-file", default=None,
                   help="Optional path to save the running transcript as JSON.")
    args = p.parse_args(argv)

    if args.list_devices:
        from .audio import list_devices
        print(list_devices())
        return 0

    if not args.project:
        p.error("--project is required (or use --list-devices)")
    if not os.path.isdir(args.project):
        p.error(f"not a directory: {args.project}")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        p.error("ANTHROPIC_API_KEY is not set in the environment")

    return run(args)
