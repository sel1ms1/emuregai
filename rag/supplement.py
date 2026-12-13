"""Add official page text that `prepare` had to skip to an existing search index.

`prepare` keeps only single prose cells of 40 characters or more. Fee and grade
tables, short list items ("Fighting,") and paragraphs printed outside the tables
(the dormitory contract, the fees for cancelling a registration) were therefore
missing. This command adds them as extra passages at the end of the index.

  python supplement.py --kb kb            show what would be added
  python supplement.py --kb kb --write    add the passages and embed them

Existing passages, their IDs and their vectors are not changed. Each new passage is
a list of line numbers of a hash-checked page in emu_data/raw; its text is read from
that page again whenever it is cited (see emu_rag.indexed_source_context).
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np

import emu_rag

ROMAN_TITLE = re.compile(r"^(?:[IVX]+\s*\.|CHAPTER\b)", re.I)
# Grade scales and drafting notes; nothing a student could ask about.
FURNITURE = re.compile(r"^(?:EASTERN MEDITERRANEAN UNIVERSITY|In (?:the )?(?:event|case) of|of these regulations|\(?By-?law|"
                       r"\(?Regulations? under|\(?\d+/\d{4}|\(Acts|This regulation also|Name – Surname|Student No|"
                       r"Name of the Dormitory|Room No|Signature)", re.I)
MAX_CHARS = 2200


TURKISH = re.compile(r"[ğışĞİŞ]")
CAPTION = re.compile(r"^Table\s*\d", re.I)


def prose(line):
    return line["cells"][-1] if line["cells"] else line["text"]


def english(line):
    return len(TURKISH.findall(line["text"])) < 4


def content_cells(line):
    """Populated cells of a row without article numbers and clause labels."""
    return [c for i, c in zip(line["columns"], line["cells"]) if (i > 0 or line["data"])
            and not emu_rag.CLAUSE_LABEL.fullmatch(c) and not emu_rag.ARTICLE_NUMBER.fullmatch(c)]


def missing_groups(lines, indexed):
    """Runs of neighbouring lines that contain text the index does not have."""
    first_row = next((i for i, l in enumerate(lines) if l["row"] is not None), len(lines))

    def covered(line):
        return line["row"] is not None and any((line["row"], c) in indexed for c in line["columns"])

    def section(line):
        return line["row"] is not None and ROMAN_TITLE.match(prose(line)) and len(content_cells(line)) <= 1 and len(prose(line)) < 130

    groups, i = [], 0
    while i < len(lines):
        line = lines[i]
        if line["row"] is None:  # Paragraphs outside the tables; before the first row it is the title page.
            j = i
            while j < len(lines) and lines[j]["row"] is None:
                j += 1
            part = []
            for k in range(i, j) if i > first_row else []:
                text = lines[k]["text"]
                if FURNITURE.match(text):
                    continue
                if text.upper() == text and len(text) > 12 and any(lines[p]["text"].upper() != lines[p]["text"] for p in part):
                    groups.append(("paragraphs", part))
                    part = []
                part.append(k)
            if part:
                groups.append(("paragraphs", part))
            i = j
            continue
        cells = content_cells(line)
        if covered(line) or not cells or section(line) or not english(line):
            i += 1
            continue
        if len(cells) >= 2:
            a = i  # Start at the sentence that introduces the table.
            while a > 0 and i - a < 4 and lines[a - 1]["row"] is not None and not lines[a]["article"] \
                    and (lines[a - 1]["data"] == line["data"] or not lines[a - 1]["data"]) and len(prose(lines[a - 1])) < 700:
                a -= 1
                if len(prose(lines[a])) > 160 or prose(lines[a]).rstrip().endswith((".", ":")):
                    break
            b = i
            while b + 1 < len(lines) and lines[b + 1]["row"] is not None and not lines[b + 1]["article"] \
                    and lines[b + 1]["data"] == line["data"] and len(prose(lines[b + 1])) < 160 \
                    and not (line["data"] and b + 1 > i and content_cells(lines[b + 1])[:1] == ["Class Average"]):
                b += 1
            groups.append(("table", list(range(a, b + 1))))
            i = b + 1
        elif len(cells[0]) >= 40 and not prose(line).rstrip().endswith(","):
            groups.append(("cell", [i]))
            i += 1
        elif 5 <= len(cells[0]) and not cells[0].isupper() and not prose(line).rstrip().endswith((".", ":")):
            # A short list item means little alone: keep its whole list and the lead-in.
            def back_to(endings):
                a = i
                while a > 0 and lines[a - 1]["row"] is not None and not lines[a]["article"] and i - a < 40:
                    a -= 1
                    if prose(lines[a]).rstrip().endswith(endings) or ": " in prose(lines[a])[-40:] or lines[a]["article"]:
                        return a
                return None
            a = back_to((":", " ;"))
            if a is None:
                a = back_to((".", ":", ";")) or i
            b = i
            while b + 1 < len(lines) and prose(lines[b]).rstrip().endswith((",", "or", "and")) and lines[b + 1]["row"] is not None \
                    and not lines[b + 1]["article"] and english(lines[b + 1]):
                b += 1
            if b > a:
                groups.append(("list", list(range(a, b + 1))))
            i = b + 1
        else:
            i += 1
    merged = []
    for kind, run in groups:
        if merged:
            last_kind, last = merged[-1]
            size = sum(len(lines[k]["text"]) for k in [*last, *run])
            together = "table" in (kind, last_kind) and run[0] - last[-1] <= 3 and size < 3200 \
                and not CAPTION.match(lines[run[0]]["text"]) and not lines[run[0]]["article"] \
                and (kind != "paragraphs" or lines[run[0]]["text"].startswith("(")) \
                and (not lines[run[0]]["data"] or last_kind == "paragraphs" or (last_kind == "paragraphs" and CAPTION.match(lines[last[-1]]["text"])))
            if together:
                if last_kind == "paragraphs" and CAPTION.match(lines[last[-1]]["text"]):
                    last = last[-1:]
                merged[-1] = ("table", list(range(last[0], run[-1] + 1)))
                continue
        merged.append((kind, run))
    merged = [(k, run) for k, run in merged if not any(set(run) < set(other) for _, other in merged)]
    return [(k, run) for k, run in merged if sum(len(lines[x]["text"]) for x in run) >= 40
            and not (k == "paragraphs" and all(lines[x]["text"].upper() == lines[x]["text"] for x in run))]


def is_lead(line):
    return prose(line).rstrip().endswith((":", ";", ".")) or prose(line).lower().startswith("contract")


def split_long(lines, kind, run):
    """Split long runs between lines, repeating a list's lead-in; a line is never cut."""
    limit = 3200 if kind == "table" else MAX_CHARS
    lead = [run[0]] if kind == "list" and is_lead(lines[run[0]]) else []
    parts, size = [[]], 0
    for k in run:
        if parts[-1] and size + len(lines[k]["text"]) > limit:
            parts.append(list(lead))
            size = 0
        parts[-1].append(k)
        size += len(lines[k]["text"])
    return parts


def build(kb):
    units = [json.loads(x) for x in (kb / "units.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    units = [u for u in units if "lines" not in u]
    documents = {}
    for unit in units:
        documents.setdefault(unit["document_id"], []).append(unit)
    added = []
    for members in documents.values():
        base = members[0]
        raw = (kb.resolve().parent.parent / "emu_data" / "raw" / base["raw_file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != base["raw_sha256"]:
            raise ValueError("Original source integrity mismatch: " + base["raw_file"])
        lines = emu_rag.page_lines(raw)
        rows = emu_rag.raw_rows(raw)
        layout = emu_rag.source_layout(rows)
        indexed = {(u["row_zero_based"], u["cell_zero_based"]) for u in members}
        for kind, run in missing_groups(lines, indexed):
            for part in split_long(lines, kind, run):
                quote = "\n".join(lines[k]["text"] for k in part)
                if len(quote) < 40:
                    continue
                heading = emu_rag.lines_heading(lines, layout, part)
                added.append({
                    "id": f"{base['document_id']}:lines:{part[1] if len(part) > 1 else part[0]}-{part[-1]}",
                    **{k: base[k] for k in ("document_id", "document_title", "category", "source_url", "raw_file", "raw_sha256")},
                    "row_zero_based": next((lines[k]["row"] for k in part if lines[k]["row"] is not None), None),
                    "cell_zero_based": None, "lines": part, "kind": kind,
                    "parser_article_number": None, "clause": None, "amendment_note": None,
                    "quote": quote, "quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
                    "search_text": base["document_title"] + "\n" + (heading + "\n" if heading else "") + quote,
                })
    return units, added


def windows_for(unit):
    """One window for the passage and one per line, so a single table row can match."""
    title, quote = unit["document_title"], unit["quote"].split("\n")
    heading = unit["search_text"][len(title) + 1:-len(unit["quote"])].strip()
    intro = quote[0] if len(quote) > 1 and quote[0].rstrip().endswith((":", ",")) else ""
    texts = [unit["search_text"][i:i + 1600] for i in range(0, len(unit["search_text"]), 1200)]
    for line in quote:
        if len(quote) > 1 and len(line) >= 8 and line != intro:
            texts.append("\n".join(x for x in (title, heading, intro[-300:], line[:900]) if x))
    return list(dict.fromkeys(texts))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kb", type=Path, default=Path("kb"))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    units, added = build(args.kb)
    for unit in added:
        print(f"\n== {unit['id']} [{unit['kind']}] {unit['search_text'].split(chr(10))[0][:50]}\n" + unit["quote"])
    print(f"\n{len(added)} passages, {sum(len(u['quote']) for u in added)} characters")
    if not args.write:
        return
    meta = emu_rag.json_read(args.kb / "index.json")
    if emu_rag.digest(meta["model"]) != meta["digest"]:
        raise ValueError("Embedding model changed; rebuild index")
    windows = emu_rag.json_read(args.kb / "windows.json")
    keep = [i for i, w in enumerate(windows) if w["unit_index"] < len(units) and not w.get("lead")]
    windows = [windows[i] for i in keep]
    vectors = [np.load(args.kb / "vectors.npy", allow_pickle=False)[keep]]
    new = [{"unit_index": len(units) + n, "text": text} for n, u in enumerate(added) for text in windows_for(u)]
    # List items are also searched together with the sentence that introduces the list.
    contexts = emu_rag.unit_contexts(args.kb, units)
    new += [{"unit_index": n, "text": f"{u['document_title']}\n{contexts[u['id']]['lead']}\n{emu_rag.tidy(u['quote'])}", "lead": True}
            for n, u in enumerate(units) if contexts[u["id"]]["lead"]]
    for start in range(0, len(new), 16):
        vectors.append(emu_rag.embed(meta["model"], [w["text"] for w in new[start:start + 16]]))
    # CRLF on every system: index.json stores the checksum of exactly these bytes, and
    # .gitattributes makes git check the file out the same way for everyone.
    blob = "".join(json.dumps(u, ensure_ascii=False) + "\r\n" for u in units + added).encode("utf-8")
    (args.kb / "units.jsonl").write_bytes(blob)
    np.save(args.kb / "vectors.npy", np.vstack(vectors))
    emu_rag.json_write(args.kb / "windows.json", windows + new)
    meta.update(units_sha256=hashlib.sha256(blob).hexdigest(), window_count=len(windows) + len(new))
    emu_rag.json_write(args.kb / "index.json", meta)
    print(f"Index now has {len(units) + len(added)} passages and {len(windows) + len(new)} windows")


if __name__ == "__main__":
    main()
