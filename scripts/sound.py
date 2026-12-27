"""릴스 배경음악과 효과음을 계산으로 직접 만든다. 외부 음원을 쓰지 않으므로 음원 사용 허락이 필요 없다.

reel.py가 부른다. 장면이 바뀌는 시각(박자)에 맞춰 효과음을 넣고, 곡은 seed마다 조와 멜로디가 달라진다.
"""
import wave

import numpy as np

SR = 48000
# 빠르기, 코드 진행(음계의 몇 번째 음), 드럼 모양(16칸), 멜로디 음색
STYLES = {
    "bright": dict(bpm=112, chords=[0, 4, 5, 3], kick="x...x...x...x...", clap="....x.......x...", hat="..x...x...x...xx", tone="pluck"),
    "groove": dict(bpm=96, chords=[5, 3, 0, 4], kick="x......x..x.....", clap="....x.......x...", hat="x.x.x.x.x.x.x.xx", tone="keys"),
    "drive": dict(bpm=124, chords=[5, 5, 3, 4], kick="x...x...x...x..x", clap="....x.......x...", hat="..x...x...x...x.", tone="bass"),
}
SCALE = [0, 2, 4, 5, 7, 9, 11]  # 장음계


def midi(n):
    return 440 * 2 ** ((n - 69) / 12)


def note(degree, base):
    return base + 12 * (degree // 7) + SCALE[degree % 7]


def band(x, lo, hi):
    """lo~hi Hz만 남긴다. 경계는 부드럽게 깎는다."""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def tone(freq, sec, decay, bright, attack=0.004):
    """배음을 더한 음. bright가 클수록 높은 배음이 오래 남는다."""
    t = np.arange(int(sec * SR)) / SR
    out = np.zeros(len(t))
    for k in range(1, 13):
        if freq * k > 12000:
            break
        out += np.sin(2 * np.pi * freq * k * t + k) * np.exp(-k / bright) * np.exp(-t * decay * (1 + 0.25 * k))
    fade = np.minimum(1, np.arange(len(t))[::-1] / (0.02 * SR))
    return out * np.minimum(1, t / attack) * fade


class Mix:
    def __init__(self, sec):
        self.buf = np.zeros((2, int(sec * SR) + SR * 3))

    def add(self, x, at, gain, pan=0.0):
        i = int(at * SR)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:self.buf.shape[1] - i]
        self.buf[0, i:i + len(x)] += x * gain * min(1, 1 - pan)
        self.buf[1, i:i + len(x)] += x * gain * min(1, 1 + pan)


def drums(rng):
    t = np.arange(int(0.32 * SR)) / SR
    kick = np.sin(2 * np.pi * (48 * t + 110 / 32 * (1 - np.exp(-t * 32)))) * np.exp(-t * 11)
    kick[:240] += rng.standard_normal(240) * np.linspace(0.25, 0, 240)
    n = rng.standard_normal(int(0.25 * SR))
    tn = np.arange(len(n)) / SR
    env = sum(np.where(tn >= d, np.exp(-(tn - d) * r), 0) for d, r in ((0, 160), (0.011, 160), (0.022, 24)))
    clap = band(n * env, 900, 6500)
    hat = band(rng.standard_normal(int(0.09 * SR)), 7500, 15000) * np.exp(-np.arange(int(0.09 * SR)) / SR * 55)
    return kick, clap / np.abs(clap).max(), hat / np.abs(hat).max()


def whoosh(rng, sec=0.7):
    """장면이 바뀌는 순간 가장 커지는 바람 소리. 낮은 소리에서 높은 소리로 지나간다."""
    n = int(sec * SR)
    t, src, out = np.linspace(0, 1, n), rng.standard_normal(n), np.zeros(n)
    for i, f in enumerate(np.geomspace(300, 7000, 9)):
        out += band(src, f * 0.75, f * 1.3) * np.exp(-((t - 0.2 - 0.07 * i) / 0.16) ** 2) / (1 + i * 0.12)
    return out / np.abs(out).max() * np.sin(np.pi * t) ** 0.7


def impact():
    t = np.arange(int(0.9 * SR)) / SR
    return np.sin(2 * np.pi * (42 * t + 60 / 14 * (1 - np.exp(-t * 14)))) * np.exp(-t * 5)


def pop():
    t = np.arange(int(0.12 * SR)) / SR
    return np.sin(2 * np.pi * (520 * t + 900 * t ** 2 * 4)) * np.exp(-t * 38) * np.minimum(1, t / 0.002)


def bell(freq):
    t = np.arange(int(1.6 * SR)) / SR
    return sum(np.sin(2 * np.pi * freq * r * t) * a * np.exp(-t * d) for r, a, d in ((1, 1, 3), (2.0, 0.5, 5), (3.01, 0.22, 8), (4.2, 0.1, 12)))


def make(path, cuts, total, style, seed):
    """cuts: 장면이 바뀌는 시각(초), total: 전체 길이(초). path에 wav를 쓴다."""
    s, rng = STYLES[style], np.random.default_rng(seed)
    beat = 60 / s["bpm"]
    key = 48 + int(rng.integers(-3, 4))
    drop, last = cuts[0], cuts[-1]  # 첫 전환부터 드럼이 들어오고, 마지막 장면에서 드럼이 빠진다
    end = total - 0.25
    chords_bus, drum_bus, lead_bus, fx = (Mix(total) for _ in range(4))
    kick, clap, hat = drums(rng)
    kicks = []
    step = beat / 4
    motif = [int(d) for d in rng.choice([0, 1, 2, 4, 5], 8)]
    rhythm = [i for i in range(16) if i in (0, 3, 6, 8, 11, 14) or rng.random() < 0.12]
    lead_in = round(drop / step)  # 드럼이 들어오는 순간이 마디의 첫 박이 되게 센다
    for i in range(int(end / step) + 1):
        at, pos, bar = i * step, (i - lead_in) % 16, (i - lead_in) // 16
        if at >= end:
            break
        root = s["chords"][bar % 4]
        if pos == 0 or i == 0:
            for j, d in enumerate((0, 2, 4, 7)):
                length = min(beat * 4, total - at + 0.3)
                chords_bus.add(tone(midi(note(root + d, key + (0 if root > 3 else 12))), length, 0.4, 1.8, 0.03), at, 0.15, (-0.5, 0.4, -0.2, 0.6)[j])
        if at >= drop - 0.01:
            if pos in (0, 3, 6, 8, 11, 14):
                chords_bus.add(tone(midi(note(root, key - 12 if root <= 3 else key - 24)), beat * 0.7, 2.5, 1.6), at, 0.4)
            full = at < last - 0.01
            if s["kick"][pos] == "x" and (full or pos == 0):
                drum_bus.add(kick, at, 0.85)
                kicks.append(at)
            if s["clap"][pos] == "x" and full:
                drum_bus.add(clap, at, 0.42, 0.05)
            if s["hat"][pos] == "x" and full:
                drum_bus.add(hat, at, 0.2 * (0.75 + 0.5 * rng.random()), 0.25)
        if pos in rhythm:
            d = motif[(rhythm.index(pos) + (bar % 2) * 2) % 8]
            octave = 12 if s["tone"] == "bass" else 24
            f = midi(note(root + d, key + octave - (12 if root > 3 else 0)))
            shape = {"pluck": (0.5, 7, 1.8), "keys": (0.9, 3.5, 1.0), "bass": (0.35, 9, 3.0)}[s["tone"]]
            lead_bus.add(tone(f, *shape), at, 0.34 if at >= drop else 0.3, 0.35 if i % 2 else -0.35)
    # 킥이 울릴 때 화음을 살짝 눌러 박자를 살린다
    t = np.arange(chords_bus.buf.shape[1]) / SR
    duck = np.ones(len(t))
    for k in kicks:
        a, b = int(k * SR), int((k + 0.28) * SR)
        duck[a:b] = np.minimum(duck[a:b], 0.45 + 0.55 * np.linspace(0, 1, b - a) ** 0.8)[:len(duck[a:b])]
    # 효과음: 첫 화면 톡, 전환마다 바람 소리, 첫 전환에 묵직한 소리, 마지막 장면에 종소리
    fx.add(pop(), 0.12, 0.4)
    for i, c in enumerate(cuts):
        w = whoosh(rng)
        fx.add(w, c - 0.42, 0.42, 0.3 if i % 2 else -0.3)
        fx.add(pop(), c + 0.1, 0.28)
    fx.add(impact(), drop, 0.6)
    fx.add(bell(midi(note(s["chords"][round((last - drop) / beat) // 4 % 4] + 4, key + 24))), last + 0.1, 0.16)
    wet = lead_bus.buf * 0.9 + chords_bus.buf * 0.35 + fx.buf * 0.25
    tail = int(1.3 * SR)
    room = np.stack([band(rng.standard_normal(tail), 250, 6000) * np.exp(-np.arange(tail) / SR * 4.5) for _ in range(2)])
    room /= np.sqrt((room ** 2).sum(1, keepdims=True))
    size = 2 ** int(np.ceil(np.log2(wet.shape[1] + tail)))
    rev = np.fft.irfft(np.fft.rfft(wet, size) * np.fft.rfft(room, size), size)[:, :wet.shape[1]]
    out = chords_bus.buf * duck + lead_bus.buf * (0.4 + 0.6 * duck) + drum_bus.buf + fx.buf + rev * 0.28
    out = out[:, :int(total * SR)]
    out = np.stack([band(c, 32, 17000) for c in out])
    out = np.tanh(out / np.percentile(np.abs(out), 99.9) * 0.8) / np.tanh(0.8)
    fade = int(0.9 * SR)
    out[:, -fade:] *= np.cos(np.linspace(0, np.pi / 2, fade)) ** 1.2
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(out.T * 0.64, -1, 1) * 32767).astype("<i2").tobytes())
