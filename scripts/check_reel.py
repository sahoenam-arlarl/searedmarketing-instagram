"""인스타그램이 릴스 영상을 받아들이는지 확인한다. 발행은 하지 않는다. python3 scripts/check_reel.py <폴더>"""
import os
import subprocess
import sys
from pathlib import Path

from ig import ApiError, find_account
from publish import reel, wait

sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
base, uid = find_account()
try:
    container = reel(Path(sys.argv[1]), base, uid, f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/{sha}", "check")
    wait(base, container)
except ApiError as e:
    sys.exit(str(e))
print("영상 처리 확인 완료. 발행하지 않았습니다.")
