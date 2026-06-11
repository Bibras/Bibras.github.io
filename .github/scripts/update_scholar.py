#!/usr/bin/env python3
"""Fetch citation metrics from a Google Scholar profile and write scholar-stats.json.

Runs monthly via GitHub Actions. Google Scholar has no official API and may serve a
CAPTCHA to datacenter IPs, so this script fails gracefully: if it cannot parse valid
numbers, it leaves the existing scholar-stats.json untouched and exits 0.
"""
import json
import re
import sys
import datetime
import urllib.request

SCHOLAR_USER = "mzYLgeIAAAAJ"
URL = "https://scholar.google.com/citations?user=%s&hl=en" % SCHOLAR_USER
OUT = "scholar-stats.json"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch():
    req = urllib.request.Request(URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read().decode("utf-8", "ignore")


def parse(html):
    # The stats table holds six numbers: Citations(all, since), h-index(all, since),
    # i10-index(all, since). We take the "all-time" value of each (indices 0, 2, 4).
    nums = re.findall(r'<td class="gsc_rsb_std">(\d+)</td>', html)
    if len(nums) < 6:
        raise ValueError("expected >=6 stat cells, got %d (likely blocked/changed)" % len(nums))
    citations, hindex, i10 = int(nums[0]), int(nums[2]), int(nums[4])
    if citations <= 0:
        raise ValueError("parsed zero citations; treating as invalid")
    return citations, hindex, i10


def main():
    try:
        html = fetch()
        citations, hindex, i10 = parse(html)
    except Exception as exc:  # noqa: BLE001 - any failure -> keep existing file
        print("Scholar fetch/parse failed: %s" % exc)
        print("Leaving %s unchanged." % OUT)
        return 0

    data = {
        "citations": citations,
        "hindex": hindex,
        "i10index": i10,
        "updated": datetime.date.today().isoformat(),
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")
    print("Updated %s -> %s" % (OUT, data))
    return 0


if __name__ == "__main__":
    sys.exit(main())
