"""발행 결과를 텔레그램으로 알린다. 토큰과 chat id는 절대 출력하지 않는다.

python3 scripts/notify.py        발행 결과 알림. 시크릿이 없거나 전송에 실패해도 오류로 끝나지 않는다.
python3 scripts/notify.py test   연결 확인용 메시지. 실패하면 오류로 끝난다.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()


def send(text):
    """성공하면 None, 실패하면 이유를 돌려준다."""
    missing = [n for n, v in (("TELEGRAM_BOT_TOKEN", TOKEN), ("TELEGRAM_CHAT_ID", CHAT)) if not v]
    if missing:
        return "시크릿이 없습니다: " + ", ".join(missing)
    data = urllib.parse.urlencode({"chat_id": CHAT, "text": text}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=data, timeout=20):
            return None
    except urllib.error.HTTPError as e:
        hint = {400: "chat id가 틀렸거나 봇에게 먼저 말을 걸지 않았습니다", 401: "봇 토큰이 틀렸습니다",
                403: "봇이 차단됐거나 대화를 시작하지 않았습니다", 404: "봇 토큰이 틀렸습니다"}.get(e.code, "")
        return f"텔레그램 응답 {e.code} {hint}"
    except Exception as e:  # 주소에 토큰이 있으므로 오류 내용은 찍지 않는다
        return f"텔레그램 연결 실패 ({type(e).__name__})"


def result_text():
    folder = os.environ.get("POSTED_FOLDER", "")
    if folder:
        topic = json.loads((Path(folder) / "content.json").read_text(encoding="utf-8")).get("topic", "")
        link = json.loads((Path(folder) / "posted.json").read_text()).get("permalink", "https://www.instagram.com/searedmarketing/")
        return f"✅ @searedmarketing 발행 완료\n{topic}\n{link}"
    if os.environ.get("PUBLISH_OUTCOME") == "failure":
        return f"⚠️ @searedmarketing 발행 실패\n원인 확인: {os.environ.get('RUN_URL', '')}"
    return None  # 새로 발행한 것이 없으면 알리지 않는다


if sys.argv[1:] == ["test"]:
    problem = send("🔔 @searedmarketing 발행 알림이 연결되었습니다.")
    sys.exit(problem and f"실패: {problem}")
try:
    text = result_text()
    print("알릴 내용이 없습니다." if text is None else send(text) or "텔레그램 알림을 보냈습니다.")
except Exception as e:
    print(f"알림을 건너뜁니다 ({type(e).__name__})")
