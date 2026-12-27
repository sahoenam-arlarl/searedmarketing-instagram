"""오늘(한국시간) 카드(캐러셀)나 릴스를 발행한다. posted.json이 있으면 건너뛴다.

posts/<날짜>/ 매일 정오 게시물, races/<날짜>/ 금요일 아침 대회 소식, reels/<날짜>/ 화·목·토 저녁 릴스.
한 번에 한 편만 발행하고, 여러 편이 남아 있으면 이 순서대로다.
"""
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ig import ApiError, call, find_account

ROOTS = ("posts", "races", "reels")


def wait(base, container):
    for _ in range(30):
        status = call(base, f"{container}?fields=status_code")["status_code"]
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            sys.exit(f"이미지·영상 처리 실패: {container} {status}")
        time.sleep(10)
    sys.exit(f"이미지·영상 처리 시간 초과: {container}")


def carousel(folder, base, uid, raw, caption):
    images = sorted(folder.glob("[0-9][0-9].jpg"))
    if not 2 <= len(images) <= 10:
        sys.exit(f"{folder}: 이미지는 2~10장이어야 합니다 (현재 {len(images)}장)")
    children = [call(base, f"{uid}/media", image_url=f"{raw}/{p.as_posix()}", is_carousel_item="true")["id"] for p in images]
    for c in children:
        wait(base, c)
    return call(base, f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]


def reel(folder, base, uid, raw, caption):
    if not (folder / "reel.mp4").exists() or not (folder / "cover.jpg").exists():
        sys.exit(f"{folder}: reel.mp4와 cover.jpg가 있어야 합니다")
    url = f"{raw}/{folder.as_posix()}"
    return call(base, f"{uid}/media", media_type="REELS", video_url=f"{url}/reel.mp4", cover_url=f"{url}/cover.jpg",
                share_to_feed="true", caption=caption)["id"]


def publish(folder, base, uid, raw):
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    make = reel if folder.parts[0] == "reels" else carousel
    parent = make(folder, base, uid, raw, caption)
    wait(base, parent)
    posted = {"id": call(base, f"{uid}/media_publish", creation_id=parent)["id"]}
    done = folder / "posted.json"
    done.write_text(json.dumps(posted))  # 중복 발행을 막기 위해 가장 먼저 기록한다
    if os.environ.get("GITHUB_OUTPUT"):  # 텔레그램 알림이 읽는다
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"posted={folder.as_posix()}\n")
    try:
        posted["permalink"] = call(base, f"{posted['id']}?fields=permalink")["permalink"]
        done.write_text(json.dumps(posted))
    except (ApiError, KeyError) as e:
        print("게시물 주소 확인 실패:", e)
    print("발행 완료:", folder, posted)


def write_history():
    rows = []
    for done in sorted((d for r in ROOTS for d in Path(r).glob("*/posted.json")), key=lambda d: (d.parent.name, d.parts[0] != "races")):
        posted = json.loads(done.read_text())
        spec = json.loads((done.parent / "content.json").read_text(encoding="utf-8"))
        rows.append([done.parent.name, spec["category"], spec["topic"], posted["id"], posted.get("permalink", "")])
    Path("data").mkdir(exist_ok=True)
    with open("data/history.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["date", "category", "topic", "media_id", "permalink"])
        w.writerows(rows)


def main():
    today = datetime.now(timezone(timedelta(hours=9))).date().isoformat()  # 한국시간
    ready = [f for f in (Path(r) / today for r in ROOTS) if (f / "caption.txt").exists()]
    waiting = [f for f in ready if not (f / "posted.json").exists()]
    if not waiting:
        print(f"{today}: " + ("이미 발행했습니다." if ready else "발행할 것이 없습니다."))
        return
    folder = waiting[0]
    base, uid = find_account()
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    try:
        publish(folder, base, uid, f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}")
    except ApiError as e:
        sys.exit(str(e))
    write_history()


if __name__ == "__main__":
    main()
