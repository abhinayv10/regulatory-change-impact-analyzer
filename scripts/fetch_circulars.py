"""Download recent public RBI and SEBI circular PDFs for the synthetic benchmark.

Uses the repo's own scrapers (monitor/), so a run also shows whether they still
work against the live sites. Writes data/circulars/<id>.pdf (SEBI) or <id>.txt (RBI, whose PDF host
rejected scripted downloads on 10 Dec 2026) and
data/circulars/manifest.json (URLs, titles, sha256, fetch date). The PDFs are
not committed; re-run this script to rebuild the folder.

    python scripts/fetch_circulars.py --rbi 10 --sebi 12
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from monitor.rbi_scraper import RBIScraper  # noqa: E402
from monitor.sebi_scraper import SEBIScraper  # noqa: E402

OUT = ROOT / "data" / "circulars"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rbi", type=int, default=10)
    ap.add_argument("--sebi", type=int, default=12)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else []
    for m in manifest:
        m.setdefault("format", "pdf")
    have = {m.get("pdf_url") or m.get("text_url") for m in manifest}

    for scraper, limit in ((RBIScraper(), args.rbi), (SEBIScraper(), args.sebi)):
        items = scraper.fetch_index()
        print(f"{scraper.__class__.__name__}: {len(items)} circulars listed")
        got = 0
        for item in items:
            if got >= limit:
                break
            if hasattr(scraper, "fetch_text"):  # RBI: PDFs blocked, HTML text works
                url = scraper.text_url(item)
                if not url:
                    continue
                got += 1
                if url in have:
                    continue
                text = scraper.fetch_text(item)
                if not text:
                    got -= 1
                    print(f"  skip (no text): {item['title'][:60]}")
                    continue
                cid = f"{item['source'].lower()}_{hashlib.sha256(url.encode()).hexdigest()[:10]}"
                (OUT / f"{cid}.txt").write_text(text, encoding="utf-8")
                manifest.append({**item, "text_url": url, "id": cid, "format": "txt",
                                 "sha256": hashlib.sha256(text.encode()).hexdigest(),
                                 "fetched": dt.date.today().isoformat()})
                have.add(url)
                print(f"  saved {cid}: {item['title'][:70]}")
                time.sleep(1)
                continue
            try:
                url = scraper.resolve_pdf_url(item)
            except Exception as e:  # one bad page should not stop the run
                print(f"  skip (page failed): {item['title'][:60]}: {e}")
                continue
            if not url:
                print(f"  skip (no PDF link): {item['title'][:60]}")
                continue
            got += 1
            if url in have:
                continue
            try:
                pdf = scraper.fetch_with_backoff(url).content
            except Exception as e:
                got -= 1
                print(f"  skip (download failed): {item['title'][:60]}: {e}")
                continue
            cid = f"{item['source'].lower()}_{hashlib.sha256(url.encode()).hexdigest()[:10]}"
            (OUT / f"{cid}.pdf").write_bytes(pdf)
            manifest.append({**item, "pdf_url": url, "id": cid, "format": "pdf",
                             "sha256": hashlib.sha256(pdf).hexdigest(),
                             "fetched": dt.date.today().isoformat()})
            have.add(url)
            print(f"  saved {cid}: {item['title'][:70]}")
            time.sleep(1)
    manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    print(f"{len(manifest)} circulars in {OUT}")


if __name__ == "__main__":
    main()
