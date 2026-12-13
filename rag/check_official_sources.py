"""Compare the local source copies with the live official EMU regulation pages.

For every source page in the index this downloads the official page and reports:
  SAME     the live page is byte-identical to the local copy (citations match exactly)
  TEXT OK  the page bytes differ but every indexed quotation is still on the live page
  CHANGED  the page changed; lists indexed quotations no longer found on the live page
  ERROR    the page could not be downloaded

Run from the rag folder:  .\\.venv\\Scripts\\python.exe check_official_sources.py --kb kb
Nothing is modified; re-scrape and rebuild the index if pages changed.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import requests

import emu_rag as app


def words(text):
    # Whitespace-insensitive: the page's inline tags split text at arbitrary points.
    return re.sub(r"\s+", "", text.replace("\xa0", " ")).casefold()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kb", type=Path, default=Path("kb"))
    parser.add_argument("--report", type=Path, default=Path("official_source_check.json"))
    args = parser.parse_args()
    units = app.read_jsonl_bytes((args.kb / "units.jsonl").read_bytes())
    pages = {}
    for unit in units:
        pages.setdefault(unit["source_url"], {"title": unit["document_title"],
            "raw_sha256": unit["raw_sha256"], "units": []})["units"].append(unit)
    report, changed = [], 0
    for url, page in sorted(pages.items(), key=lambda item: item[1]["title"]):
        entry = {"title": page["title"], "url": url}
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
        except requests.RequestException as error:
            entry.update(status="ERROR", detail=str(error)[:300])
            print(f"ERROR    {page['title']}: {error}")
            report.append(entry)
            continue
        if hashlib.sha256(response.content).hexdigest() == page["raw_sha256"]:
            entry["status"] = "SAME"
            print(f"SAME     {page['title']}")
        else:
            rows = app.raw_rows(response.content)
            live = words("".join("".join(c.itertext()) for row in rows for c in row))
            missing = [{"unit_id": u["id"], "quote_start": words(u["quote"])[:120]}
                       for u in page["units"] if words(u["quote"]) not in live]
            if missing:
                entry.update(status="CHANGED", missing_quotes=missing)
                changed += 1
                print(f"CHANGED  {page['title']}: {len(missing)} of {len(page['units'])} indexed quotations not found on the live page")
            else:
                entry["status"] = "TEXT_SAME"
                print(f"TEXT OK  {page['title']} (page bytes differ, every indexed quotation still present)")
        report.append(entry)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(pages) - changed} of {len(pages)} pages unchanged. Report: {args.report}")
    raise SystemExit(1 if changed or any(r["status"] == "ERROR" for r in report) else 0)


if __name__ == "__main__":
    main()
