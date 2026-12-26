"""네이버 블로그 글이 준비되면 텔레그램으로 알린다. blog/ready.json을 읽는다."""
import json
import sys
from pathlib import Path

from notify import send

ready = json.loads(Path("blog/ready.json").read_text(encoding="utf-8"))
problem = send("\n".join(["📝 [시어드] 네이버 블로그 글 준비 완료", ready["title"], "",
                          "복사하러 가기: " + ready["page"],
                          "네이버 글쓰기: https://blog.naver.com/kvdvm/postwrite"]))
sys.exit(problem and f"실패: {problem}")
