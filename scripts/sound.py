"""릴스 배경음악과 효과음을 계산으로 직접 만든다. redline만 계정 주인이 만든 곡을 쓴다.

reel.py가 부른다. 장면이 바뀌는 시각(박자)에 맞춰 효과음을 넣고, 곡은 seed마다 조와 멜로디가 달라진다.
"""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
# 빠르기, 코드 진행(음계의 몇 번째 음), 드럼 모양(16칸), 멜로디 음색
STYLES = {
    "bright": dict(bpm=112, chords=[0, 4, 5, 3], kick="x...x...x...x...", clap="....x.......x...", hat="..x...x...x...xx", tone="pluck"),
    "groove": dict(bpm=96, chords=[5, 3, 0, 4], kick="x......x..x.....", clap="....x.......x...", hat="x.x.x.x.x.x.x.xx", tone="keys"),
    "drive": dict(bpm=124, chords=[5, 5, 3, 4], kick="x...x...x...x..x", clap="....x.......x...", hat="..x...x...x...x.", tone="bass"),
    "battle": dict(level=0.66, bpm=140),  # 제품 릴스용. 크게 치는 드럼과 북이 주인공이다 (battle 함수)
    # 제품 릴스용. 계정 주인이 만든 곡 "Redline Sovereign". drops는 비트가 터지는 시각(초)이고 첫 전환에 맞춘다
    "redline": dict(bpm=126.68, file="redline-sovereign.mp3", drops=[39.39, 106.97, 47.93, 30.87]),
}
TRACKS = Path("/mnt/project-files/instagram/music")  # 저장소가 공개라서 원곡은 올리지 않고 프로젝트 파일에 둔다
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


def saw(freq, n):
    t = np.arange(n) / SR
    return sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, int(min(40, 9000 / freq)) + 1))


def guitar(freq, sec, mute):
    """거칠게 찌그러뜨린 파워코드(근음, 5도, 옥타브). mute면 짧게 끊어 친다."""
    n = int(sec * SR)
    t = np.arange(n) / SR
    x = sum(saw(freq * r * d, n) for r in (1, 1.498, 2) for d in (0.997, 1.004)) * np.exp(-t * (16 if mute else 1.6))
    x = band(np.tanh(x * 1.6), 85, 3800 if not mute else 2200)
    return x * np.minimum(1, t / 0.003) * np.minimum(1, (n - np.arange(n)) / (0.015 * SR)) / 2.2


def brass(freq, sec):
    n = int(sec * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 16):  # 세게 불수록 높은 배음이 뒤늦게 열린다
        out += np.sin(2 * np.pi * freq * k * t) / k ** 0.8 * (1 - np.exp(-t * 90 / k)) * np.exp(-t * (2 + 0.5 * k))
    return out * np.minimum(1, (n - np.arange(n)) / (0.03 * SR))


def taiko(rng, freq=62, sec=0.7):
    t = np.arange(int(sec * SR)) / SR
    x = np.sin(2 * np.pi * (freq * t + freq * 1.1 / 22 * (1 - np.exp(-t * 22)))) * np.exp(-t * 6.5)
    skin = band(rng.standard_normal(len(t)), 180, 1500) * np.exp(-t * 45)
    return np.tanh((x + skin / np.abs(skin).max() * 0.5) * 1.7)


def battle(cuts, total, rng):
    beat = 60 / STYLES["battle"]["bpm"]
    step, drop, last = beat / 4, cuts[0], cuts[-1]
    key = 38 + int(rng.integers(-2, 3))  # 기타 가장 낮은 줄 부근
    minor = [0, 2, 3, 5, 7, 8, 10]
    roots = [[0, 0, 5, 6], [0, 5, 6, 0], [0, 6, 5, 6]][int(rng.integers(3))]
    chug = ["x.....x...x.....", "x.....x.....x...", "x..x..x...x....."][int(rng.integers(3))]
    run = [[0, 7, 12, 7, 15, 7, 12, 7], [0, 12, 7, 12, 3, 12, 7, 12], [12, 7, 3, 7, 0, 7, 3, 7]][int(rng.integers(3))]
    tonal, drum, fx = Mix(total), Mix(total), Mix(total)
    big, small = taiko(rng), taiko(rng, 105, 0.35)
    t = np.arange(int(0.34 * SR)) / SR
    click = band(rng.standard_normal(len(t)), 1800, 6000) * np.exp(-t * 170)
    kick = np.tanh(2.8 * np.sin(2 * np.pi * (52 * t + 190 / 42 * (1 - np.exp(-t * 42)))) * np.exp(-t * 9)) + click / np.abs(click).max() * 0.55
    noise = band(rng.standard_normal(len(t)), 700, 8000)
    snare = np.tanh(noise / np.abs(noise).max() * 3 * np.exp(-t * 13) + 1.3 * np.sin(2 * np.pi * (185 * t + 60 / 40 * (1 - np.exp(-t * 40)))) * np.exp(-t * 18))
    toms = [taiko(rng, f, 0.45) for f in (175, 140, 110, 85)]  # 높은 톰에서 낮은 톰으로 굴러 내려온다
    ch = np.arange(int(1.6 * SR)) / SR
    crash = band(rng.standard_normal(len(ch)), 3500, 14000) * np.exp(-ch * 3)
    crash /= np.abs(crash).max()
    hat = band(rng.standard_normal(int(0.06 * SR)), 7000, 14000) * np.exp(-np.arange(int(0.06 * SR)) / SR * 70)
    hat /= np.abs(hat).max()
    lead_in = round(drop / step)
    finish = round(total / step) - 6  # 마지막 한 방
    fills = {round(c / step) - k: 8 - k for c in cuts[1:] for k in range(1, 9)}  # 전환 전 두 박은 톰 연타
    kicks = []
    for i in range(finish + 1):
        at, pos, bar = i * step, (i - lead_in) % 16, (i - lead_in) // 16
        root = minor[roots[bar % 4]] + key - (12 if roots[bar % 4] > 3 else 0)
        if i == finish:
            tonal.add(guitar(midi(key), total - at + 0.3, False), at, 1.1)
            tonal.add(brass(midi(key + 12), 0.9), at, 0.45)
            for x, g in ((big, 1.0), (kick, 0.7), (crash, 0.4)):
                drum.add(x, at, g)
            break
        note_up = midi(root + 24 + run[i % 8] + (12 if root < key else 0))
        tonal.add(tone(note_up, 0.16, 16, 2.6), at, (0.22 if i % 4 else 0.36) * (1 if i >= lead_in else 0.6 + 0.6 * i / lead_in), 0.4 if i % 2 else -0.4)
        if i < lead_in:  # 첫 장면: 점점 빨라지는 북으로 몰아간다
            left = lead_in - i
            if left > 8 and left % 8 == 0 or 4 < left <= 8 and left % 2 == 0 or left <= 4:
                drum.add(big if left % 4 == 0 else small, at, 1.0 if left % 4 == 0 else 0.7)
                drum.add(snare, at, 0.25 + 0.5 * i / lead_in)
            continue
        if chug[pos] == "x":
            hold = pos == 0
            for side, cents in ((-0.6, 0.9975), (0.6, 1.0025)):
                tonal.add(guitar(midi(root) * cents, beat * (1.2 if hold else 0.6), False), at + (0.004 if side > 0 else 0), 0.42, side)
            tonal.add(tone(midi(root - 12 if root > 34 else root), beat * 0.24, 6, 2.0), at, 0.3)
        if pos in (0, 6, 12) and bar % 2 == 0:
            for d in (0, 7, 12):
                tonal.add(brass(midi(root + 24 + d), 0.5), at, 0.15, 0.25 if d == 7 else -0.15)
        if i in fills:  # 톰 연타: 뒤로 갈수록 세게
            k = fills[i]
            drum.add(toms[k // 2], at, 0.75 + 0.05 * k, 0.5 - 0.33 * (k // 2))
            drum.add(snare, at, 0.2 + 0.07 * k)
            if k % 4 == 0:
                drum.add(kick, at, 0.95)
                kicks.append(at)
            continue
        if pos in (0, 3, 6, 8, 10) or pos == 14 and bar % 2:
            drum.add(kick, at, 1.0 if pos in (0, 8) else 0.8)
            kicks.append(at)
        if pos in (4, 12):
            drum.add(snare, at, 1.0, 0.05)
            drum.add(toms[2], at, 0.45)
        elif rng.random() < 0.3:
            drum.add(snare, at, 0.13, 0.2)  # 사이사이 작게 치는 스네어
        if pos % 2 == 0:
            drum.add(hat, at, 0.2 if pos % 4 else 0.13, 0.3)
        if pos in (0, 6, 11):
            drum.add(big if pos == 0 else toms[3], at, 0.75 if pos == 0 else 0.5, -0.25)
    rise = np.arange(int(drop * SR)) / (drop * SR)
    fx.add(band(rng.standard_normal(len(rise)), 900, 9000) * rise ** 2.5, 0, 0.16)
    for i, c in enumerate(cuts):
        fx.add(whoosh(rng, 0.5), c - 0.32, 0.38, 0.3 if i % 2 else -0.3)
        fx.add(crash, c, 0.34, -0.2)
        fx.add(impact(), c, 0.6 if c == drop else 0.3)
    t = np.arange(tonal.buf.shape[1]) / SR
    duck = np.ones(len(t))
    for k in kicks:
        a, b = int(k * SR), int((k + 0.13) * SR)
        duck[a:b] = np.minimum(duck[a:b], 0.35 + 0.65 * np.linspace(0, 1, b - a))[:len(duck[a:b])]
    wet = tonal.buf * 0.25 + drum.buf * 0.5 + fx.buf * 0.3  # 드럼에 울림을 넉넉히 줘 큰 공간에서 치는 느낌을 낸다
    # 휴대폰 스피커는 낮은 소리를 거의 못 낸다. 북 가죽과 스네어가 들리는 250Hz 위를 키워야 드럼이 크게 들린다
    hits = np.stack([band(c, 32, 17000) * 0.55 + band(c, 250, 9000) * 1.7 for c in drum.buf])
    return tonal.buf * duck * 0.9 + np.tanh(hits * 1.1) * 1.1 + fx.buf, wet


def track(path, cuts, total, s, part):
    """곡에서 part번째 터지는 부분을 첫 전환에 맞춰 잘라 쓴다."""
    source = TRACKS / s["file"]
    if not source.exists():
        sys.exit(f"{source}가 없습니다. music을 battle로 바꿔 만드세요.")
    start = s["drops"][part % len(s["drops"])] - cuts[0]
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-t", str(total), "-i", str(source),
                          "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    out = np.frombuffer(raw, "<f4").reshape(-1, 2).T[:, :int(total * SR)]
    out = out / out.std() * 0.34  # 고른 부분마다 음량이 달라 똑같이 맞춘다
    fx, rng = Mix(total), np.random.default_rng(part)
    for i, c in enumerate(cuts):
        fx.add(whoosh(rng, 0.5), c - 0.32, 0.12, 0.3 if i % 2 else -0.3)
    out = np.tanh(out + fx.buf[:, :out.shape[1]]) * 0.57
    head, tail = int(0.01 * SR), int(1.2 * SR)
    out[:, :head] *= np.linspace(0, 1, head)
    out[:, -tail:] *= np.cos(np.linspace(0, np.pi / 2, tail))
    save(path, out)


def save(path, out):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(out.T, -1, 1) * 32767).astype("<i2").tobytes())


def make(path, cuts, total, style, seed, part=0):
    """cuts: 장면이 바뀌는 시각(초), total: 전체 길이(초). path에 wav를 쓴다."""
    if "file" in STYLES[style]:
        return track(path, cuts, total, STYLES[style], part)
    rng = np.random.default_rng(seed)
    dry, wet = battle(cuts, total, rng) if style == "battle" else song(cuts, total, STYLES[style], rng)
    tail = int(1.3 * SR)
    room = np.stack([band(rng.standard_normal(tail), 250, 6000) * np.exp(-np.arange(tail) / SR * 4.5) for _ in range(2)])
    room /= np.sqrt((room ** 2).sum(1, keepdims=True))
    size = 2 ** int(np.ceil(np.log2(wet.shape[1] + tail)))
    rev = np.fft.irfft(np.fft.rfft(wet, size) * np.fft.rfft(room, size), size)[:, :wet.shape[1]]
    out = (dry + rev * 0.28)[:, :int(total * SR)]
    out = np.stack([band(c, 32, 17000) for c in out])
    out = np.tanh(out / np.percentile(np.abs(out), 99.9) * 0.8) / np.tanh(0.8)
    level = 0.64 * STYLES[style].get("level", 1)
    fade = int(0.9 * SR)
    out[:, -fade:] *= np.cos(np.linspace(0, np.pi / 2, fade)) ** 1.2
    save(path, out * level)


def song(cuts, total, s, rng):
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
    return chords_bus.buf * duck + lead_bus.buf * (0.4 + 0.6 * duck) + drum_bus.buf + fx.buf, wet
