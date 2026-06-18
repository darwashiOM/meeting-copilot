"""Capture audio from an input device and hand back a 16 kHz mono float32 array.

To capture *system* audio (what other participants say) rather than your mic,
install a virtual loopback device (e.g. BlackHole), route the call's output into
it, and select it with --device. Any input device works for testing.
"""
from __future__ import annotations

import threading

TARGET_SR = 16000


def list_devices() -> str:
    import sounddevice as sd
    lines = ["index  in-ch  name"]
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0:
            lines.append(f"{i:>5}  {d['max_input_channels']:>5}  {d['name']}")
    return "\n".join(lines)


def _resample(x, sr_in: int, sr_out: int = TARGET_SR):
    import numpy as np
    if sr_in == sr_out:
        return x.astype("float32")
    n_out = int(round(len(x) * sr_out / sr_in))
    t_in = np.linspace(0.0, 1.0, num=len(x), endpoint=False)
    t_out = np.linspace(0.0, 1.0, num=n_out, endpoint=False)
    return np.interp(t_out, t_in, x).astype("float32")


def record_until(stop_event: threading.Event, device=None):
    """Record mono from `device` until `stop_event` is set; return (audio, 16000)."""
    import numpy as np
    import sounddevice as sd

    dev = device if device is not None else sd.default.device[0]
    sr = int(sd.query_devices(dev, "input")["default_samplerate"])
    frames: list = []

    def callback(indata, _frames, _time, _status):
        frames.append(indata.copy())

    with sd.InputStream(device=device, channels=1, samplerate=sr,
                        dtype="float32", callback=callback):
        stop_event.wait()

    if not frames:
        return np.zeros(0, dtype="float32"), TARGET_SR
    audio = np.concatenate(frames, axis=0).reshape(-1)
    return _resample(audio, sr), TARGET_SR
