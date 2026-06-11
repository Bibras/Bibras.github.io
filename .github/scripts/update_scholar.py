#!/usr/bin/env python3
"""Fetch citation metrics from a Google Scholar profile and write scholar-stats.json.

Runs monthly via GitHub Actions. Two strategies, in order:

1. SerpApi (reliable). If the SERPAPI_KEY env var is set, use SerpApi's official
   google_scholar_author engine. Free tier = 100 searches/month; this uses 1.
2. Direct scrape (best effort). Google Scholar has no official API and often serves
   a 403/CAPTCHA to datacenter IPs, so this is a fallback only.

Either way the script fails gracefully: if it cannot obtain valid numbers it leaves
the existing scholar-stats.json untouched and exits 0 (so the site keeps last good data).
"""
import json
import os
import re
import sys
import datetime
import urllib.request
import urllib.parse

SCHOLAR_USER = "mzYLgeIAAAAJ"
URL = "https://scholar.google.com/citations?user=%s&hl=en" % SCHOLAR_USER
OUT = "scholar-stats.json"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def from_serpapi(key):
    """Reliable path via SerpApi's google_scholar_author engine."""
    params = urllib.parse.urlencode({
        "engine": "google_scholar_author",
        "author_id": SCHOLAR_USER,
        "api_key": key,
        "hl": "en",
    })
    req = urllib.request.Request("https://serpapi.com/search.json?" + params, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    table = {list(row.keys())[0]: list(row.values())[0] for row in data["cited_by"]["table"]}
    citations = int(table["citations"]["all"])
    hindex = int(table["h_index"]["all"])
    i10 = int(table["i10_index"]["all"])
    if citations <= 0:
        raise ValueError("SerpApi returned zero citations")
    return citations, hindex, i10


def fetch_html():
    req = urllib.request.Request(URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read().decode("utf-8", "ignore")


def parse_html(html):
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
    key = os.environ.get("SERPAPI_KEY", "").strip()
    citations = hindex = i10 = None
    try:
        if key:
            print("Using SerpApi.")
            citations, hindex, i10 = from_serpapi(key)
        else:
            print("No SERPAPI_KEY set; attempting direct scrape (may be blocked).")
            citations, hindex, i10 = parse_html(fetch_html())
    except Exception as exc:  # noqa: BLE001 - any failure -> keep existing file
        print("Metrics fetch failed: %s" % exc)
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
