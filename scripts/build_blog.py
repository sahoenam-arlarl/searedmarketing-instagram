"""네이버 블로그 복사 페이지를 만든다: python3 scripts/build_blog.py <출력>/index.html (최근 7편)"""
import base64
import io
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
RAW = "https://raw.githubusercontent.com/sahoenam-arlarl/searedmarketing-instagram/main/"


def embed(block):
    im = ImageOps.exif_transpose(Image.open(ROOT / block["img"])).convert("RGB")
    im.thumbnail((640, 800))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=78)
    block["data"] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    block["url"] = RAW + block["img"]  # 네이버는 이 공개 주소에서 사진을 가져간다


closing = json.loads((ROOT / "blog/closing.json").read_text(encoding="utf-8"))
posts = []
for f in sorted(ROOT.glob("blog/*/post.json"), reverse=True)[:7]:
    post = json.loads(f.read_text(encoding="utf-8"))
    if not any("closing" in b for b in post["blocks"]):
        sys.exit(f"{f}: 제품·할인 안내 자리({{\"closing\": true}})가 없습니다.")
    blocks = [{"small": closing["disclosure"]}]
    for b in post["blocks"]:
        # 제품 사진은 글마다 product_img로 바꿀 수 있다
        blocks += [{**c, "img": post.get("product_img", c["img"])} if "img" in c else dict(c)
                   for c in closing["blocks"]] if "closing" in b else [b]
    for b in blocks:
        if "img" in b:
            embed(b)
    text = "".join(b.get("p", "") + b.get("h", "") + "".join(b.get("list", []) + b.get("steps", [])) for b in post["blocks"])
    print(f"{post['id']}: 본문 {len(re.sub(r'\s', '', text))}자(공백 제외), 사진 {sum('img' in b for b in blocks)}장")
    posts.append({"id": post["id"], "title": post["title"], "tags": post["tags"], "blocks": blocks})
data = json.dumps({"posts": posts, "note": closing["note_title"]}, ensure_ascii=False).replace("<", "\\u003c")
html = (ROOT / "blog/template.html").read_text(encoding="utf-8")
Path(sys.argv[1]).write_text(html.replace("/*DATA*/{}", data), encoding="utf-8")
