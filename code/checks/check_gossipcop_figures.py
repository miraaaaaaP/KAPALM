"""Recompute the five GossipCop figures from the raw crawl (read-only).

Usage:
    python check_gossipcop_figures.py <gossipcop folder> [<cleaned ids csv>]
Example:
    python check_gossipcop_figures.py ~/Desktop/gossipcop_all/fakenewsnet_dataset/gossipcop ~/Desktop/gossipcop_clean2_ids.csv

Layout expected: <folder>/<fake|real>/<id>/news content.json  (field "text").

Prints, with the denominator of each figure stated:
  A. "Gossip Cop" mentioned (regex gossip ?cop), share of fake and of real  -- raw crawl
  B. fewer than 100 words, share of fake and of real                        -- raw crawl, and cleaned list if given
  C. identical-text groups with both labels (count of groups, count of articles)
     -- on the articles that pass the 50-word and 70%-Latin rules.
     Compare the number of groups with 99 from clean_gossipcop.py: if it matches, the definitions agree.
"""
import csv
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

root = os.path.expanduser(sys.argv[1])
ids_csv = os.path.expanduser(sys.argv[2]) if len(sys.argv) > 2 else None
GC = re.compile(r"gossip ?cop", re.I)


def latin_share(t):
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if ord(c) < 0x250) / len(letters)


arts = {}
for lab in ("fake", "real"):
    d = os.path.join(root, lab)
    for aid in os.listdir(d):
        p = os.path.join(d, aid, "news content.json")
        if not os.path.exists(p):
            continue
        try:
            t = json.load(open(p, encoding="utf-8")).get("text", "") or ""
        except Exception:
            continue
        arts[(lab, aid)] = t

n = {l: sum(1 for k in arts if k[0] == l) for l in ("fake", "real")}
print("raw crawl:", n, "total", sum(n.values()))


def share(keys, f):
    out = {}
    for l in ("fake", "real"):
        ks = [k for k in keys if k[0] == l]
        out[l] = (sum(1 for k in ks if f(arts[k])), len(ks))
    return out


def show(name, r):
    print(f"  {name}: " + ", ".join(f"{l} {a}/{b} = {a/b:.1%}" for l, (a, b) in r.items() if b))


print("\nA. mentions 'Gossip Cop' (raw crawl)")
show("mention", share(list(arts), lambda t: bool(GC.search(t))))

print("\nB. fewer than 100 words")
show("raw crawl", share(list(arts), lambda t: len(t.split()) < 100))
if ids_csv:
    ids = set()
    for r in csv.DictReader(open(ids_csv, encoding="utf-8")):
        ids.add((r["label"], str(r["id"])))
    kept = [k for k in arts if k in ids]
    print("  cleaned list matched:", len(kept), "of", len(ids))
    show("cleaned list", share(kept, lambda t: len(t.split()) < 100))

print("\nC. identical texts with both labels")
ok = [k for k, t in arts.items() if len(t.split()) >= 50 and latin_share(t) >= 0.70]
print("  articles passing 50 words and 70% Latin:", len(ok))
groups = defaultdict(list)
for k in ok:
    h = hashlib.md5(re.sub(r"\s+", " ", arts[k].lower()).strip().encode("utf-8")).hexdigest()
    groups[h].append(k)
conf = [g for g in groups.values() if len({k[0] for k in g}) == 2]
print("  groups with both labels:", len(conf), " articles in them:", sum(len(g) for g in conf))
print("  (clean_gossipcop.py reported 99 groups: if equal, the definitions match)")
