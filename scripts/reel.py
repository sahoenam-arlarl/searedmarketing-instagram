"""python3 scripts/reel.py <폴더>: reel.json의 장면을 이어 reel.mp4(1080x1920)와 cover.jpg를 만든다.

reel.json: {"scenes": [{"photo": "assets/photos/a.jpg", "title": "첫 줄<br>둘째 줄", "text": "설명",
                        "dark": true, "focus": [0.5, 0.5], "sec": 3}]}
"music"에 bright, groove, drive, battle, redline 중 하나를 적으면 그 분위기로, 없으면 앞의 셋 중에서 폴더 이름에 따라 고른다.
redline은 "part"(0~3)로 곡의 어느 부분을 쓸지 정한다.
끝에는 assets/contact.json의 제품 문의 장면이 자동으로 붙는다. 장면 길이는 음악 박자에 맞게 조금씩 조정된다. photo 대신 "video": "assets/clips/a.mp4"를 쓰면 움직이는 장면이 된다. 영상이 장면보다 조금 짧으면 느리게 튼다.
photo와 video는 저장소 기준 경로, focus는 잘라 낼 때 남길 중심(가로, 세로)이다. dark, focus, sec, text는 없어도 된다.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageOps

import sound

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
TOP, PH = 690, 860  # 사진 위치와 높이. 위아래는 인스타그램 버튼과 글에 가려지는 영역을 피한다
FADE, ZOOM = 9, 0.05  # 장면 전환 프레임 수, 장면마다 사진이 커지는 정도

CSS = """@font-face{font-family:P;src:url(%s/assets/PretendardVariable.woff2);font-weight:45 920}
*{box-sizing:border-box;margin:0}body{width:1080px;font-family:P;word-break:keep-all}
.s{width:1080px;height:1920px;position:relative;overflow:hidden;background:#f4efe6;color:#17130f}
.d{background:#17130f;color:#f4efe6}
.t{position:absolute;left:72px;right:72px;bottom:1282px}
h1{font-size:104px;line-height:1.14;font-weight:850;letter-spacing:-.045em}h1 b{color:#dd4035}
p{font-size:46px;line-height:1.42;font-weight:550;letter-spacing:-.02em;margin-top:22px}p b{font-weight:800}
img{position:absolute;left:72px;top:1590px;height:44px}"""


def backgrounds(scenes, tmp):
    chrome = next((c for c in map(shutil.which, ("google-chrome", "chromium", "chromium-browser")) if c), None)
    if not chrome:
        sys.exit("Chrome을 찾지 못했습니다.")
    body = "".join(
        f'<div class="s{" d" if s.get("dark") else ""}"><div class="t"><h1>{s["title"]}</h1>'
        + (f'<p>{s["text"]}</p>' if s.get("text") else "")
        + f'</div><img src="{ROOT.as_uri()}/assets/logo-{"paper" if s.get("dark") else "ink"}.png"></div>' for s in scenes)
    page, shot = Path(tmp) / "r.html", Path(tmp) / "r.png"
    page.write_text(f"<meta charset=utf-8><style>{CSS % ROOT.as_uri()}</style>{body}", encoding="utf-8")
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files",
                    "--virtual-time-budget=4000", f"--window-size={W},{H * len(scenes)}", f"--screenshot={shot}", page.as_uri()],
                   check=True, capture_output=True, timeout=120)
    sheet = Image.open(shot).convert("RGB")
    return [sheet.crop((0, H * i, W, H * (i + 1))) for i in range(len(scenes))]


def frame(bg, photo, focus, t):
    """t(0~1)만큼 천천히 확대한 사진을 배경에 얹는다."""
    pw, ph = photo.size
    scale = min(pw / W, ph / PH) / (1 + ZOOM * t)
    w, h = W * scale, PH * scale
    x, y = (pw - w) * focus[0], (ph - h) * focus[1]
    out = bg.copy()
    out.paste(photo.resize((W, PH), Image.BICUBIC, box=(x, y, x + w, y + h)), (0, TOP))
    return out


def clip(path, n):
    """영상에서 장면에 쓸 n장을 고른다. 영상이 짧으면 최대 0.7배속까지 늦춘다."""
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                          check=True, capture_output=True, text=True).stdout.strip().split(",")
    w, h = map(int, size[:2])
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"fps={FPS}", "-frames:v", str(n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    frames = [Image.frombytes("RGB", (w, h), raw[i:i + w * h * 3]) for i in range(0, len(raw), w * h * 3)]
    if len(frames) < n * 0.7:
        sys.exit(f"{path}: 영상이 장면보다 너무 짧습니다 ({len(frames) / FPS:.1f}초, 장면 {n / FPS:.1f}초)")
    out = []
    for k in range(n):
        at = k * (len(frames) - 1) / max(1, n - 1) if len(frames) < n else k
        a = int(at)
        out.append(Image.blend(frames[a], frames[a + 1], at - a) if at - a > 0.02 and a + 1 < len(frames) else frames[a])
    return out


def main():
    folder = Path(sys.argv[1])
    spec = json.loads((folder / "reel.json").read_text(encoding="utf-8"))
    contact = json.loads((ROOT / "assets/contact.json").read_text(encoding="utf-8"))
    scenes = spec["scenes"] + [{"photo": contact["photo"], "title": contact["title"], "text": "<br>".join(contact["lines"]), "dark": True, "sec": 3.2}]
    seed = zlib.crc32(folder.resolve().name.encode())
    style = spec.get("music") or ("bright", "drive", "groove")[seed % 3]
    if style not in sound.STYLES:
        sys.exit(f"music은 {', '.join(sound.STYLES)} 중 하나여야 합니다.")
    beat, at, ends = 60 / sound.STYLES[style]["bpm"], 0, []
    for s in scenes:  # 장면이 센박에서 바뀌도록 길이를 두 박 단위로 맞춘다
        at += 2 * max(1, round(s.get("sec", 3) / beat / 2 + 0.15))
        ends.append(at * beat)
    marks = [0] + [round(e * FPS) for e in ends]
    counts = [b - a for a, b in zip(marks, marks[1:])]
    if not 3 <= len(scenes) <= 8 or not 8 <= sum(counts) / FPS <= 30:
        sys.exit("장면은 3~8개, 전체 길이는 8~30초여야 합니다.")
    photos = [clip(str(ROOT / s["video"]), n) if "video" in s else ImageOps.exif_transpose(Image.open(ROOT / s["photo"])).convert("RGB")
              for s, n in zip(scenes, counts)]
    with tempfile.TemporaryDirectory() as tmp:
        bgs = backgrounds(scenes, tmp)
    work = tempfile.TemporaryDirectory()
    wav = Path(work.name) / "sound.wav"
    sound.make(wav, ends[:-1], marks[-1] / FPS, style, seed, spec.get("part", 0))
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-i", str(wav), "-shortest", "-vf", "scale=out_color_matrix=bt709",
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-flags", "+cgop", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", str(folder / "reel.mp4")], stdin=subprocess.PIPE)
    last = None
    for i, (s, n) in enumerate(zip(scenes, counts)):
        focus = s.get("focus", [0.5, 0.5])
        for k in range(n):
            moving = isinstance(photos[i], list)
            img = frame(bgs[i], photos[i][k] if moving else photos[i], focus, 0 if moving else k / n)
            if i == 0 and k == 0:
                img.save(folder / "cover.jpg", quality=93)
            if last and k < FADE:
                img = Image.blend(last, img, (k + 1) / (FADE + 1))
            enc.stdin.write(img.tobytes())
        last = frame(bgs[i], photos[i][-1] if moving else photos[i], focus, 0 if moving else 1)
    enc.stdin.close()
    if enc.wait():
        sys.exit("영상 만들기 실패")
    work.cleanup()
    print(f"{sum(counts) / FPS:.1f}초, 음악 {style} 저장: {folder / 'reel.mp4'}")


if __name__ == "__main__":
    main()
