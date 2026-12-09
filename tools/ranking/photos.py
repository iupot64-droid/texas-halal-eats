"""Merge real Google-listing photos into data.json and make a contact sheet.

Input: photos JSON exported from the browser collector
       {place_id: {name, gid, cover, owner:[...], err}}
Rules (Topu, 2026-12-08): only photos the restaurant posted or its own
listing's cover; never made-up, stock or AI images. A photo is used only when
the Google listing name matches the site's place name. No photo -> no image.

  python3 photos.py data.json photos.json contact.html          # sheet only
  python3 photos.py data.json photos.json contact.html --apply  # also write data.json
"""
import html
import json
import re
import sys
from difflib import SequenceMatcher

SIZE = "=w800-h500-k-no"
GEN = re.compile(r"\b(restaurant|kitchen|grill|cafe|café|catering|and|&|the|halal|llc|inc|tx|houston|dallas)\b", re.I)


def core(name):
    return re.sub(r"[^a-z0-9 ]", "", GEN.sub(" ", name.lower().replace("’", "'").replace("'", ""))).split()


def same_place(site_name, google_name):
    a, b = " ".join(core(site_name)), " ".join(core(google_name))
    if not a or not b:
        return False
    return a in b or b in a or SequenceMatcher(None, a, b).ratio() >= 0.8


def pick(rec):
    # the listing's own cover photo first, then a dish photo from the listing
    for u in [rec.get("cover") or ""] + [x["url"] for x in rec.get("dishes") or []]:
        if u:
            return u + SIZE
    return ""


def main(data_path, photos_path, sheet_path, apply=False):
    d = json.load(open(data_path))
    if photos_path.endswith(".tsv"):
        # id<TAB>url lines; the browser already checked the listing name
        ph = {}
        names = {p["id"]: p["n"] for p in d["places"]}
        for line in open(photos_path):
            pid, _, url = line.rstrip("\n").partition("\t")
            if pid and url:
                ph[pid] = {"name": names.get(pid, ""), "cover": url}
    else:
        ph = json.load(open(photos_path))
    rows, used, skipped = [], 0, []
    for p in d["places"]:
        rec = ph.get(p["id"])
        if not rec or rec.get("err"):
            continue
        if not same_place(p["n"], rec.get("name", "")):
            skipped.append((p["n"], rec.get("name", "")))
            continue
        url = pick(rec)
        if not url:
            continue
        used += 1
        rows.append((p, url, "listing cover" if rec.get("cover") else "dish photo"))
        if apply:
            p["img"] = url
            p["imgc"] = "Photo: restaurant's Google listing"
    cards = "".join(
        f'<figure><img loading="lazy" src="{html.escape(u)}" alt=""><figcaption><b>{html.escape(p["n"])}</b>'
        f'<br>{html.escape(p.get("city", ""))} · {src}</figcaption></figure>' for p, u, src in rows)
    miss = "".join(f"<li>{html.escape(a)} ≠ {html.escape(b)}</li>" for a, b in skipped)
    none = [p for p in d["places"] if p["id"] not in ph]
    miss += "".join(f"<li>{html.escape(p['n'])} ({html.escape(p.get('city', ''))}): no reliable photo yet, plain card</li>" for p in none)
    open(sheet_path, "w").write(
        "<!doctype html><meta charset=utf-8><title>Photo check</title><style>body{font:14px system-ui;margin:20px}"
        "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:14px}"
        "img{width:100%;aspect-ratio:16/10;object-fit:cover;border-radius:8px;background:#eee}</style>"
        f"<h1>Restaurant photos: {used} places</h1><main>{cards}</main>"
        f"<h2>No photo (shown as a plain card)</h2><ul>{miss}</ul>")
    if apply:
        json.dump(d, open(data_path, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"{used} photos, {len(skipped)} skipped for name mismatch")


if __name__ == "__main__":
    main(*sys.argv[1:4], apply="--apply" in sys.argv)
