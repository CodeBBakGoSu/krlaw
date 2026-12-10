"""Get the corpus from legalize-kr into data/legalize-kr (git-ignored).

  python3 scripts/fetch.py --all                  # shallow clone of the whole corpus (~large)
  python3 scripts/fetch.py 개인정보보호법/법률 정부조직법/법률   # a few files via raw.githubusercontent

Respects a 1 s delay between raw requests (legalize-kr robots.txt crawl-delay).
"""
import argparse
import subprocess
import sys
import time
import urllib.parse
import urllib.request

from krlaw import CORPUS, DATA

REPO = "https://github.com/legalize-kr/legalize-kr"
RAW = "https://raw.githubusercontent.com/legalize-kr/legalize-kr/main/kr/"


def fetch_one(spec: str) -> None:
    rel = spec if spec.endswith(".md") else spec + ".md"
    dest = CORPUS / rel
    if dest.exists():
        print("skip", rel)
        return
    url = RAW + urllib.parse.quote(rel)
    req = urllib.request.Request(url, headers={"User-Agent": "krlaw-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(body)
    print("got ", rel, len(body))
    time.sleep(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="shallow-clone the whole legalize-kr repo")
    ap.add_argument("files", nargs="*", help="paths under kr/, e.g. 민법/법률")
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    if a.all:
        target = DATA / "legalize-kr"
        if target.exists():
            subprocess.run(["git", "-C", str(target), "pull", "--depth", "1"], check=True)
        else:
            subprocess.run(["git", "clone", "--depth", "1", REPO, str(target)], check=True)
        return
    if not a.files:
        sys.exit("give --all or one or more paths")
    for f in a.files:
        fetch_one(f)


if __name__ == "__main__":
    main()
