"""시어드 사진을 자동으로 모은다. 읽기 전용이며 아무것도 발행하지 않는다.

출처: 공식 사이트 제품 대표 사진, @searedmarketing, @searedkorea.
사용법: python3 scripts/fetch_photos.py <저장 폴더>
<저장 폴더>/inbox/에 새 사진만 더하고 inbox/index.json에 출처를 적는다.
한 출처가 실패해도 나머지는 계속 받는다.
"""
import functools
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import ig
from ig import FB, TOKEN, ApiError, call, find_account

SITE = "https://searedkorea.com"
IMAGES = "https://contents.sixshop.com"
HQ = "searedkorea"
# 본사 계정을 읽는 데 필요한 권한 (Meta 문서의 business_discovery)
HQ_SCOPES = {"instagram_basic", "instagram_manage_insights", "pages_read_engagement"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return res.read()


def site_photos():
    """제품 페이지 맨 위의 대표 사진만 고른다. 상세 설명 이미지는 광고 문구가 들어 있어 뺀다."""
    pages = re.findall(r"<loc>([^<]+/product/[^<]+)</loc>", get(f"{SITE}/sitemap.xml").decode())
    if not pages:
        raise ValueError("사이트맵에서 제품 페이지를 찾지 못했습니다")
    seen = set()  # 같은 사진이 여러 제품 페이지에 걸려 있다
    for page in pages:
        try:
            html = get(page).decode(errors="replace")
        except OSError as e:
            print("페이지 읽기 실패:", page, e)
            continue
        slug = page.rsplit("/", 1)[1]
        for path in dict.fromkeys(re.findall(r"imgSrc='([^']+)' class='shopProductImgMain", html)):
            if path in seen:
                continue
            seen.add(path)
            yield {"file": f"site_{slug}_{Path(path).name}", "url": IMAGES + urllib.parse.quote(path),
                   "account": "searedkorea.com", "permalink": page}


def media_fields(thumbnail):
    each = "id,media_type,media_url" + (",thumbnail_url" if thumbnail else "")
    return f"{each},caption,permalink,timestamp,children%7B{each}%7D"


def account_photos(name, posts):
    for post in posts:
        for m in post.get("children", {}).get("data", []) or [post]:
            # 릴스는 표지 사진만 받는다
            url = m.get("media_url") if m.get("media_type") == "IMAGE" else m.get("thumbnail_url")
            if url:
                yield {"file": f"{name}_{m['id']}.jpg", "url": url, "account": name,
                       "permalink": post.get("permalink"), "date": post.get("timestamp"),
                       "type": m.get("media_type"), "caption": (post.get("caption") or "")[:300]}


def own_posts(account):
    base, uid = account
    return call(base, f"{uid}/media?limit=50&fields={media_fields(True)}").get("data", [])


def hq_posts(account):
    base, uid = account
    if base != FB:
        raise ApiError("이 토큰 방식으로는 다른 계정을 읽을 수 없습니다")
    error = None
    for thumbnail in (True, False):  # 다른 계정의 릴스 표지는 지원되지 않을 수 있다
        query = f"business_discovery.username({HQ})%7Bmedia.limit(50)%7B{media_fields(thumbnail)}%7D%7D"
        try:
            return call(base, f"{uid}?fields={query}")["business_discovery"].get("media", {}).get("data", [])
        except ApiError as e:
            if '"code":4,' in str(e):  # 호출 한도 초과는 더 불러도 소용없다
                raise
            error = error or e
    raise error


def missing_scopes():
    try:
        rows = call(FB, "me/permissions").get("data", [])
    except ApiError as e:
        return f"토큰 권한을 확인하지 못했습니다: {e}"
    granted = {r["permission"] for r in rows if r.get("status") == "granted"}
    return f"현재 권한: {sorted(granted)}\n빠진 권한: {sorted(HQ_SCOPES - granted)}"


def main():
    inbox = Path(sys.argv[1]) / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    index_path = inbox / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else []
    have = {row["file"] for row in index}
    sources = {"공식 사이트": site_photos}
    hour = datetime.now(timezone(timedelta(hours=9))).hour
    if 10 <= hour < 13:  # 예약이 늦게 시작된 날. 정오 발행이 쓸 호출 한도를 남겨 둔다
        print("정오 발행 시간대라 인스타그램은 건너뜁니다.")
    elif TOKEN:
        account = functools.lru_cache(find_account)  # 호출 한도를 아끼려고 한 번만 찾는다
        sources["@searedmarketing"] = lambda: account_photos("searedmarketing", own_posts(account()))
        sources[f"@{HQ}"] = lambda: account_photos(HQ, hq_posts(account()))
    failed = []
    for name, read in sources.items():
        try:
            photos = list(read())
        except (ApiError, OSError, ValueError, SystemExit) as e:
            failed.append(name)
            print(f"::warning::{name} 읽기 실패: {e}")
            if name == f"@{HQ}":
                print(missing_scopes())
            continue
        new = 0
        for photo in photos:
            url = photo.pop("url")
            if photo["file"] in have:
                continue
            try:
                (inbox / photo["file"]).write_bytes(get(url))
            except OSError as e:
                print("내려받기 실패:", photo["file"], type(e).__name__)
                continue
            index.append(photo)
            have.add(photo["file"])
            new += 1
        print(f"{name}: 사진 {len(photos)}장 중 새 사진 {new}장")
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    if ig.usage:
        print("앱 호출 한도 사용률(%):", ig.usage)
    if len(failed) == len(sources):
        sys.exit("모든 출처에서 실패했습니다.")


if __name__ == "__main__":
    main()
