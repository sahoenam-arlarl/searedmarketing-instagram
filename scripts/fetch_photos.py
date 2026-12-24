"""내 계정(@searedmarketing)과 @searedkorea의 공개 게시물 사진을 inbox/에 내려받는다. 읽기 전용."""
import json
import urllib.request
from pathlib import Path

from ig import ApiError, call, find_account

FIELDS = "id,caption,media_type,media_url,permalink,timestamp,children%7Bid,media_type,media_url%7D"
out = Path("inbox")
out.mkdir(exist_ok=True)
base, uid = find_account()
sources = {
    "searedmarketing": (f"{uid}/media?limit=50&fields={FIELDS}", lambda r: r.get("data", [])),
    "searedkorea": (f"{uid}?fields=business_discovery.username(searedkorea)%7Bmedia_count,media.limit(60)%7B{FIELDS}%7D%7D",
                    lambda r: r["business_discovery"].get("media", {}).get("data", [])),
}
index = []
for name, (path, read) in sources.items():
    try:
        posts = read(call(base, path))
    except ApiError as e:
        print(f"@{name} 읽기 실패: {e}")
        continue
    print(f"@{name}: 게시물 {len(posts)}개")
    for post in posts:
        items = post.get("children", {}).get("data", []) or [post]
        for m in items:
            if m.get("media_type") != "IMAGE" or not m.get("media_url"):
                continue
            file = f"{name}_{m['id']}.jpg"
            try:
                (out / file).write_bytes(urllib.request.urlopen(m["media_url"], timeout=60).read())
            except OSError as e:
                print("내려받기 실패:", file, type(e).__name__)
                continue
            index.append({"file": file, "account": name, "permalink": post.get("permalink"),
                          "date": post.get("timestamp"), "caption": (post.get("caption") or "")[:300]})
(out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
print("사진", len(index), "장")
