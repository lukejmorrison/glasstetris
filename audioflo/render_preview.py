"""Render Glassline offline from the same score and tempo map as Audioflo.

Gains match engine.scd (lead 0.24, pulse 0.07, bass 0.11, noise 0.08).
The preview starts at level 1 and steps through the level-5 B section to
the top of the drop curve, changing tempo on each loop downbeat.
"""

import math
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import theme

SR = 44100
GAINS = {"lead": 0.24, "pulse": 0.07, "bass": 0.11, "noise": 0.08}
PANS = {"lead": -0.08, "pulse": 0.12, "bass": 0.0, "noise": 0.0}
# Whole loops so each tempo change lands on the hook.
PREVIEW_PLAN = (
    (1, 1, 1.2),
    (1, 5, 4.0),
    (1, 10, 8.0),
    (1, 15, 12.0),
)


def master_amp(drive):
    amp = 0.35 + (float(drive) - 0.4) / (12.0 - 0.4) * 0.65
    return min(1.0, max(0.28, amp))


def plan_duration(score, plan):
    total = 0.0
    for loops, level, drive in plan:
        interval = theme.drop_interval_ms(level)
        total += loops * score["loopSteps"] * theme.step_seconds(interval, drive, score)
    return total


def _pan(pan):
    angle = (pan + 1.0) * 0.25 * math.pi
    return math.cos(angle), math.sin(angle)


def _envelope(n, sr, attack, release):
    env = np.ones(n, dtype=np.float64)
    if n < 2:
        return env
    a = min(n // 2, max(1, int(attack * sr)))
    r = min(n - a, max(1, int(release * sr)))
    env[:a] = np.linspace(0.0, 1.0, a, endpoint=False)
    env[-r:] = np.linspace(env[-r], 0.0, r, endpoint=True)
    return env


def _one_pole(x, coef):
    y = np.empty_like(x)
    acc = 0.0
    inv = 1.0 - coef
    for i in range(x.shape[0]):
        acc = (inv * x[i]) + (coef * acc)
        y[i] = acc
    return y


def _add(mix, start, wave, left, right):
    if start >= len(mix):
        return
    n = min(len(wave), len(mix) - start)
    mix[start:start + n, 0] += wave[:n] * left
    mix[start:start + n, 1] += wave[:n] * right


def _pulse(freq, n, sr, duty):
    # Center the wave. A 25% pulse is high for a quarter of the cycle, so the
    # raw average sits well below zero and turns into a thump once enveloped.
    phase = (np.arange(n) * (freq / sr)) % 1.0
    wave = np.where(phase < duty, 1.0, -1.0).astype(np.float64)
    wave -= (2.0 * duty) - 1.0
    return wave / max(abs(1.0 - ((2.0 * duty) - 1.0)), abs(-1.0 - ((2.0 * duty) - 1.0)))


def _triangle(freq, n, sr):
    phase = np.arange(n) * (freq / sr)
    return (2.0 / np.pi) * np.arcsin(np.sin(2.0 * np.pi * phase))


def _noise(kind, sr, rng):
    decays = (0.05, 0.11, 0.02)
    cutoffs = (320.0, 2200.0, 6500.0)
    kind = int(kind)
    decay = decays[kind]
    n = int((decay + 0.01) * sr)
    white = rng.uniform(-1.0, 1.0, n)
    coef = math.exp(-2.0 * math.pi * cutoffs[kind] / sr)
    env = np.exp(-np.arange(n) / (decay * sr))
    return _one_pole(white, coef) * env


def render_pcm(score, plan, sr=SR, voices=None, max_seconds=None):
    musical = plan_duration(score, plan)
    if max_seconds is not None:
        musical = min(musical, max_seconds)
    mix = np.zeros((int((musical + 0.6) * sr), 2), dtype=np.float64)
    rng = np.random.default_rng(7)
    t = 0.0
    step = 0
    loop_steps = score["loopSteps"]
    for loops, level, drive in plan:
        interval = theme.drop_interval_ms(level)
        dt = theme.step_seconds(interval, drive, score)
        master = master_amp(drive)
        for _ in range(loops * loop_steps):
            if t >= musical:
                return mix[: int(musical * sr)]
            for voice, ev in theme.iter_notes(score, step, level):
                if voices is not None and voice not in voices:
                    continue
                start = int(t * sr)
                gain = master * GAINS[voice]
                left, right = _pan(PANS[voice])
                if voice == "noise":
                    wave = _noise(ev[1], sr, rng) * gain
                else:
                    freq = 440.0 * (2.0 ** ((ev[1] - 69.0) / 12.0))
                    n = max(2, int(dt * ev[2] * sr))
                    if voice == "bass":
                        wave = _triangle(freq, n, sr)
                        attack, release = 0.001, 0.008
                    else:
                        duty = ev[3] if len(ev) > 3 else 0.25
                        wave = _pulse(freq, n, sr, duty)
                        attack, release = 0.004, 0.01
                    wave = wave * _envelope(n, sr, attack, release) * gain
                _add(mix, start, wave, left, right)
            t += dt
            step = (step + 1) % loop_steps
    return mix[: int(musical * sr)]


def finish(pcm, sr):
    coef = math.exp(-2.0 * math.pi * 6500.0 / sr)
    shaped = np.column_stack((_one_pole(pcm[:, 0], coef), _one_pole(pcm[:, 1], coef)))
    shaped -= shaped.mean(axis=0, keepdims=True)
    peak = float(np.max(np.abs(shaped))) if shaped.size else 0.0
    if peak > 0.0:
        shaped *= 0.89 / peak
    fade_in = min(len(shaped), int(0.012 * sr))
    fade_out = min(len(shaped) // 2, int(0.04 * sr))
    if fade_in:
        shaped[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    if fade_out:
        shaped[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]
    return shaped


def write_wav(path, pcm, sr):
    ints = np.clip(pcm, -1.0, 1.0)
    ints = (ints * 32767.0).astype(np.int16)
    with wave.open(path, "w") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes(ints.tobytes())


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(root, "previews", "glass-theme.ogg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    score = theme.load_theme()
    print("musical_seconds", round(plan_duration(score, PREVIEW_PLAN), 3))
    for loops, level, drive in PREVIEW_PLAN:
        interval = theme.drop_interval_ms(level)
        print(
            "level", level,
            "loops", loops,
            "interval", interval,
            "bpm", round(theme.bpm(interval, drive, score), 2),
        )
    pcm = finish(render_pcm(score, PREVIEW_PLAN), SR)
    wav = "/tmp/glass-theme.wav"
    write_wav(wav, pcm, SR)
    subprocess.check_call([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", wav,
        "-c:a", "libvorbis", "-q:a", "5",
        out,
    ])
    os.remove(wav)
    probe = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1",
        out,
    ], text=True).strip()
    print("wrote", out)
    print("ogg_seconds", probe)


if __name__ == "__main__":
    main()
