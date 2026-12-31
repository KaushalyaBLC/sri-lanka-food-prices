#!/usr/bin/env python3
"""Fetch a working Sri Lanka proxy and write CBSL_PROXY into the environment.

Only the scripts that read the CBSL site use CBSL_PROXY. The standard HTTP(S)_PROXY
names are avoided on purpose: git, gh and pip would pick them up too.

Usage:
  python3 scripts/get_proxy.py              # writes to $GITHUB_ENV (for Actions)
  python3 scripts/get_proxy.py --print-env  # prints export lines to stdout
"""
import concurrent.futures
import os
import re
import sys
import urllib.request

# Proxy5 LK list export (TXT). If the URL changes, update it here.
PROXY_LIST_URLS = [
    "https://www.proxy5.com/free-proxy-list/sri-lanka/?format=txt",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
]

TEST_URL = "https://www.cbsl.gov.lk/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def fetch_candidates():
    seen = set()
    candidates = []
    for url in PROXY_LIST_URLS:
        try:
            raw = urllib.request.urlopen(url, timeout=20).read().decode("utf-8", "ignore")
        except Exception as e:
            print(f"proxy list fetch failed ({url}): {e}", file=sys.stderr)
            continue
        for line in raw.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(?:https?://)?([\d.]+):(\d+)$", line)
            if m:
                p = f"http://{m.group(1)}:{m.group(2)}"
                if p not in seen:
                    seen.add(p)
                    candidates.append(p)
    return candidates


def works(proxy):
    try:
        req = urllib.request.Request(TEST_URL, headers={"User-Agent": UA})
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
        with opener.open(req, timeout=15) as r:
            if r.status == 200:
                return proxy
    except Exception:
        pass
    return None


def find_working_proxy():
    candidates = fetch_candidates()
    print(f"Testing {len(candidates)} candidates...", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for res in ex.map(works, candidates):
            if res:
                return res
    return None


def main():
    print_env = "--print-env" in sys.argv
    proxy = find_working_proxy()

    if proxy:
        lines = [f"CBSL_PROXY={proxy}"]
        if print_env:
            for l in lines:
                k, v = l.split("=", 1)
                print(f"export {k}={v}")
        else:
            github_env = os.environ.get("GITHUB_ENV")
            out = open(github_env, "a") if github_env else sys.stdout
            for l in lines:
                print(l, file=out)
            print("PROXY_OK=true", file=out)
            if github_env:
                out.close()
        print(f"Using proxy: {proxy}", file=sys.stderr)
    else:
        print("No working LK proxy found; proceeding without proxy.", file=sys.stderr)
        if not print_env:
            github_env = os.environ.get("GITHUB_ENV")
            out = open(github_env, "a") if github_env else sys.stdout
            print("PROXY_OK=false", file=out)
            if github_env:
                out.close()


if __name__ == "__main__":
    main()