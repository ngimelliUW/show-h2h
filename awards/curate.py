"""Draft season-N/curated.json: card art, stat lines and verbatim voter quotes.

    uv run python awards/curate.py N

Quotes are copied word for word from notes.json (never written by hand). Card art
is a best guess by surname from the public items list in
/private/tmp/.../cards.json (see README); check it before publishing. The count does
not depend on this file.
"""
import json, re, sys
from pathlib import Path

N = int(sys.argv[1]); D = Path(__file__).resolve().parent / f"season-{N}"
CARDS = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else []
awards = json.loads((D / "awards.json").read_text())
dos = json.loads((D / "dossier.json").read_text())
ballots = json.loads((D / "ballots.json").read_text())["ballots"]
notes = {n["index"]: n for n in json.loads((D / "notes.json").read_text())["notes"]}
ws = json.loads((D / "ws.json").read_text())["ws"] if (D / "ws.json").exists() else []
prev = json.loads((D.parent / f"season-{N-1}" / "curated.json").read_text()) if N > 1 else {}

names = dict(prev.get("names", {}))
for r in dos["pitchers"]:
    if r["pitcher"].endswith("..."): names[r["pitcher"]] = names.get(r["pitcher"], r["pitcher"].rstrip(".").rstrip("…"))
cards = dict(prev.get("cards", {}))
GUESS = {"Arrieta": "Jake Arrieta", "Tolle": "Payton Tolle", "Lloyd": "Pop Lloyd", "Foulke": "Keith Foulke",
         "Anderson": "Garret Anderson", "Painter": "Andrew Painter", "Sasaki": "Roki Sasaki",
         "Lowe": "Brandon Lowe", "Bench": "Johnny Bench", "Lombard Jr.": "Jacob Lombard"}
for short, full in GUESS.items():
    if short in cards: continue
    hit = [c for c in CARDS if c["name"] == full]
    if hit: cards[short] = max(hit, key=lambda c: c["ovr"])["uuid"]

H = {(r["player"], r["club"]): r for r in dos["hitters"]}
P = {(r["pitcher"], r["club"]): r for r in dos["pitchers"]}
wsd = json.loads((D / "dossier-ws.json").read_text()) if (D / "dossier-ws.json").exists() else None
WH = {(r["player"], r["club"]): r for r in wsd["hitters"]} if wsd else {}
WP = {(r["pitcher"], r["club"]): r for r in wsd["pitchers"]} if wsd else {}
def stats(w, H=H, P=P):
    k = (w["raw"], w["club"])
    if k in P and (w.get("kind") != "hit"):
        p = P[k]; return [[f"{p['ERA']}", "ERA"], [f"{p['W']}–{p['L']}", "record"],
                          [str(p["SO"]), "strikeouts"], [str(p["IP"]), "innings"]]
    if k in H:
        h = H[k]; return [[str(h["AVG"]), "batting average"], [str(h["HR"]), "home runs"],
                          [str(h["RBI"]), "RBI"], [str(h["OPS"]), "OPS"]]
    return None

# key on the awards page -> (ballot body, ballot field, note key)
SRC = {"mvp": ("writer", "mvp", "mvp"), "cy_young": ("writer", "cy_young", "cy_young"),
       "rookie": ("writer", "rookie", "rookie"), "manager": ("writer", "manager", "manager"),
       "relief_pitcher": ("writer", "relief_pitcher", "relief_pitcher"),
       "reliever": ("relievers", "reliever", "reliever"), "comeback": ("writer", "comeback", "comeback"),
       "hank_aaron": ("hof", "hank_aaron", "hank_aaron"), "dh": ("writer", "dh", "dh"),
       "platinum": ("staff", "best_defenders", "best_defenders")}
def first(v):
    return (v[0] if isinstance(v, list) and v else v)
def nm(x): return x if isinstance(x, str) else x["player"]
def where(b):
    return (f"{b['city']} chapter" if b["body"] == "writer" and b["city"] not in ("Birds", "Worms") else
            f"{b['city']} beat" if b["body"] == "writer" else
            f"{b['city']} coaching staff" if b["body"] == "staff" else
            "Hall of Fame panel" if b["body"] == "hof" else "Retired relievers panel")
def pick_quote(m):
    key = m["key"]; w = m["winner"]; sur = re.sub(r"\W", "", (w["player"] or "").split()[0].rstrip("."))
    cands = []
    if key == "ws_mvp":
        pool = [(v["notes"]["ws_mvp"], v["byline"], v["outlet"], "World Series MVP panel", nm(first(v["ballot"]["ws_mvp"])) == w["player"]) for v in ws]
    else:
        body, fld, nk = SRC.get(key, (None,) * 3)
        if not body: return None
        pool = []
        for i, b in enumerate(ballots):
            if b["body"] != body or fld not in b["ballot"]: continue
            n = notes[i]["notes"].get(nk)
            if n: pool.append((n, notes[i]["byline"], notes[i]["outlet"], where(b), nm(first(b["ballot"][fld])) == w["player"]))
    for text, by, outlet, wh, firstplace in pool:
        if not firstplace or sur.lower() not in text.lower(): continue
        sents = re.split(r"(?<=[.!?])\s+", text.strip())
        out = ""
        for s in sents:
            if len(out) + len(s) > 300 and out: break
            out = (out + " " + s).strip()
        if 60 <= len(out) <= 360: cands.append((abs(len(out) - 200), out, by, f"{outlet} · {wh}"))
    if not cands: return None
    _, out, by, outlet = min(cands); return {"text": out, "by": by, "outlet": outlet}

majors = {}
for m in awards["majors"]:
    e = {}
    if m["key"] == "manager":
        wn, lo = awards["record"][m["winner"]["club"]].split("-")
        e["stats"] = [[f"{wn}–{lo}", "record"], ["8 of 8", "series won"]] if awards["record"] else None
    else:
        s = stats(dict(m["winner"], kind="hit" if m["key"] in ("hank_aaron", "dh") else ""), *( (WH, WP) if m["key"] == "ws_mvp" else (H, P)))
        if s: e["stats"] = s
    if m["key"] == "platinum": e.pop("stats", None)   # a fielding award: bat numbers would mislead
    q = pick_quote(m)
    if q:
        for short, long in names.items():           # the stat sheet truncates long surnames
            q["text"] = q["text"].replace(short, long)
        e["quote"] = q
    majors[m["key"]] = {k: v for k, v in e.items() if v}
    if m["key"] == "comeback" and "quote" in majors[m["key"]]:
        majors[m["key"]].pop("stats", None)
out = {"_about": "Hand-written inputs for the site: card art per player (The Show card uuid), display names, and the stat line and quote featured beside each major award. Quotes are verbatim from notes.json. The count does not depend on this file.",
       "names": names, "cards": cards, "leaders": prev.get("leaders", []), "majors": majors}
(D / "curated.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
print({k: ("stats" in v, "quote" in v) for k, v in majors.items()})
