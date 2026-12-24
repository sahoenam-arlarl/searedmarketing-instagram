"""python3 scripts/render.py drafts/<날짜>: cards.html의 section.c 를 01.jpg, 02.jpg ... (1080x1350)로 저장한다."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

W, H = 1080, 1350
folder = Path(sys.argv[1]).resolve()
html = folder / "cards.html"
n = len(re.findall(r"<section\b", html.read_text(encoding="utf-8")))
if not 2 <= n <= 10:
    sys.exit(f"카드는 2~10장이어야 합니다 (현재 {n}장)")
chrome = next((c for c in map(shutil.which, ("google-chrome", "chromium", "chromium-browser")) if c), None)
if not chrome:
    sys.exit("Chrome을 찾지 못했습니다.")
with tempfile.TemporaryDirectory() as tmp:
    shot = Path(tmp) / "all.png"
    subprocess.run([chrome, "--headless=new", "--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files",
                    "--virtual-time-budget=4000", f"--window-size={W},{H * n}", f"--screenshot={shot}", html.as_uri()],
                   check=True, capture_output=True, timeout=120)
    sheet = Image.open(shot).convert("RGB")
for old in folder.glob("[0-9][0-9].jpg"):
    old.unlink()
for i in range(n):
    sheet.crop((0, H * i, W, H * (i + 1))).save(folder / f"{i + 1:02}.jpg", quality=93, subsampling=0)
print(f"{n}장 저장: {folder}")
