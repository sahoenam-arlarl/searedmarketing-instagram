"""네이버 글의 준비·발행 상태를 blog/status.json에 기록하고, 24시간이 지나도 발행했다는 말이 없으면 텔레그램으로 알린다.

python3 scripts/blog_status.py ready <날짜>      글이 준비됨 (매일 작업)
python3 scripts/blog_status.py published <날짜>  계정 주인이 발행했다고 말함
python3 scripts/blog_status.py remind            늦은 글이 있으면 글마다 한 번만 알림 (blog-remind 워크플로)
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from notify import send

KST = timezone(timedelta(hours=9))
FILE = Path("blog/status.json")


def remind(status, now):
    late = [i for i, s in sorted(status.items())
            if not s.get("published_at") and not s.get("reminded_at")
            and now - datetime.fromisoformat(s["ready_at"]) >= timedelta(hours=24)]
    if not late:
        print("알릴 글이 없습니다.")
        return
    titles = [json.loads(Path(f"blog/{i}/post.json").read_text(encoding="utf-8"))["title"] for i in late]
    page = json.loads(Path("blog/ready.json").read_text(encoding="utf-8"))["page"]
    problem = send("\n".join(["⏰ [시어드] 네이버 글을 아직 발행하지 않으셨나요?", *(f"· {t}" for t in titles), "",
                              "준비된 지 24시간이 지났습니다. 이미 올리셨다면 Claude에게 발행했다고 알려 주세요.",
                              "복사하러 가기: " + page]))
    if problem:
        sys.exit(f"실패: {problem}")
    for i in late:
        status[i]["reminded_at"] = now.isoformat(timespec="seconds")
    print("알림을 보냈습니다:", ", ".join(late))


def main():
    command, *ids = sys.argv[1:]
    status = json.loads(FILE.read_text(encoding="utf-8"))
    now = datetime.now(KST)
    if command == "remind":
        remind(status, now)
    elif command in ("ready", "published") and ids:
        for i in ids:
            if not Path(f"blog/{i}/post.json").exists():
                sys.exit(f"blog/{i}/post.json이 없습니다.")
            status.setdefault(i, {"ready_at": now.isoformat(timespec="seconds")})
            if command == "published":
                status[i]["published_at"] = now.isoformat(timespec="seconds")
    else:
        sys.exit(__doc__)
    FILE.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
