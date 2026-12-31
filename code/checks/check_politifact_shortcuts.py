"""Two read-only checks on PolitiFact (changes nothing).

Usage:
    python check_politifact_shortcuts.py <politifact texts folder> <entities folder>
Example:
    python check_politifact_shortcuts.py ~/Desktop/FakeNewsNet/code/fakenewsnet_dataset/politifact ~/Desktop/entities_politifact

Check 1 (era): does the article have a publish_date? Which years? Plus a proxy that does not need the
        field: the latest year (1990-2026) written in the text. Compared for articles linked to
        "Iraq War" and "Donald Trump" versus the others.
Check 2 (Twitter): for articles linked to the entity "Twitter", show how many have the word
        share/follow/tweet next to it, and a few text snippets per class.
"""
import json
import os
import re
import sys
import collections
import datetime
import random

root = os.path.expanduser(sys.argv[1])
ents = os.path.expanduser(sys.argv[2])
YEAR = re.compile(r"\b(19[89]\d|20[0-2]\d)\b")


def find_article(label, aid):
    p = os.path.join(root, label, aid, "news content.json")
    return p if os.path.exists(p) else None


def year_of(pd):
    if pd is None or pd == "":
        return None
    try:
        return datetime.datetime.utcfromtimestamp(float(pd)).year
    except Exception:
        m = YEAR.search(str(pd))
        return int(m.group(1)) if m else None


rows = []
for f in sorted(os.listdir(ents)):
    if not f.endswith(".json"):
        continue
    d = json.load(open(os.path.join(ents, f), encoding="utf-8"))
    p = find_article(d["label"], d["id"])
    if not p:
        continue
    a = json.load(open(p, encoding="utf-8"))
    text = a.get("text", "") or ""
    years = [int(y) for y in YEAR.findall(text)]
    titles = {e["title"] for e in d["entities"] if e["rho"] >= 0.15 and e["link_probability"] >= 0.02}
    rows.append({"label": d["label"], "id": d["id"], "text": text, "titles": titles,
                 "pub": year_of(a.get("publish_date")), "maxyear": max(years) if years else None,
                 "spots": [(e["spot"]) for e in d["entities"] if e["title"] == "Twitter"]})

print("articles matched to a text file:", len(rows), "of", len(os.listdir(ents)))
if not rows:
    sys.exit("No texts found. Check the folder layout: <root>/<fake|real>/<id>/news content.json")

print("\n== CHECK 1: era ==")
for lab in ("fake", "real"):
    r = [x for x in rows if x["label"] == lab]
    with_pub = [x["pub"] for x in r if x["pub"]]
    print(f"{lab}: {len(r)} articles, publish_date present in {len(with_pub)}")
    if with_pub:
        print("   publish years:", sorted(collections.Counter(with_pub).items()))
    my = [x["maxyear"] for x in r if x["maxyear"]]
    if my:
        my.sort()
        print(f"   latest year written in the text: n={len(my)}, median {my[len(my)//2]}, "
              f"share >= 2015: {sum(1 for y in my if y >= 2015)/len(my):.0%}")
for t in ("Iraq War", "Donald Trump"):
    a = [x["maxyear"] for x in rows if t in x["titles"] and x["maxyear"]]
    b = [x["maxyear"] for x in rows if t not in x["titles"] and x["maxyear"]]
    if a and b:
        a.sort(); b.sort()
        print(f"articles with '{t}': n={len(a)}, median latest year {a[len(a)//2]}; others: n={len(b)}, median {b[len(b)//2]}")

print("\n== CHECK 2: Twitter ==")
random.seed(0)
for lab in ("fake", "real"):
    r = [x for x in rows if x["label"] == lab and "Twitter" in x["titles"]]
    print(f"{lab}: {len(r)} articles linked to Twitter")
    near = 0
    snippets = []
    for x in r:
        low = x["text"].lower()
        hit = False
        for m in re.finditer("twitter", low):
            ctx = low[max(0, m.start() - 40): m.end() + 40]
            if re.search(r"share|follow|tweet|retweet|email|facebook", ctx):
                hit = True
            if len(snippets) < 40:
                snippets.append(x["text"][max(0, m.start() - 60): m.end() + 60].replace("\n", " "))
        near += hit
    if r:
        print(f"   with share/follow/tweet/email/facebook within 40 characters of the word: {near} ({near/len(r):.0%})")
    for s in random.sample(snippets, min(5, len(snippets))):
        print("   ...", s, "...")
