"""Build entity sets from TagMe output (read-only on the input folder).

Usage:
    python build_entity_sets.py <entities folder> <output prefix>
Example:
    python build_entity_sets.py ~/Desktop/entities_politifact ~/Desktop/politifact

Writes:
    <prefix>_entity_sets.json     {"fake_politifact123": {"label": "fake", "entities": [wikipedia ids]}}
    <prefix>_unique_entities.csv  id,title,n_articles,n_fake,n_real

Version: v3 (adds rule 3: JUNK set). Same rule must be used for PolitiFact and GossipCop.

Rule (our choice, tuned by hand, see methods_log): keep an annotation if
    rho >= RHO  and  link_probability >= LP
"""
import csv
import json
import os
import sys
from collections import defaultdict

RHO = 0.15
LP = 0.02

# Rule 2 (our choice, not in the paper): drop false links on common phrases.
# TagMe's rho and link_probability cannot catch them (e.g. "to win" -> Tolwin has lp 1.0).
SW = set("a an the and or but if so to of in on at by for with from as is are was were be been "
         "it its this that these those you your he she they we i me him her them us my our their "
         "his not no do does did have has had will would can could should may might just than "
         "then there here what which who whom when where why how all any some more most very".split())


# Rule 3 (v3, our choice, found by reading the GossipCop scan of kept lowercase spots):
#  - URL residue from the article text (the entity links are correct but carry no content)
#  - contraction stems left by TagMe splitting at the apostrophe ("wasn't" -> "wasn")
#  - four frequent wrong-sense links checked by eye (spot -> entity):
#    "world of" -> The World of Null-A, "pleased" -> The Pleased,
#    "request for comment" -> Request for Comments, "about me" -> About.me
# Applied to lowercase spots only. Must be applied identically to PolitiFact and GossipCop.
JUNK = {"https", "http", "www", "t.co",
        "wasn", "isn", "didn", "don", "doesn", "couldn", "wouldn", "shouldn", "haven", "hasn", "hadn", "aren", "weren",
        "world of", "pleased", "request for comment", "about me"}


def bad_spot(spot):
    words = spot.lower().replace(",", " ").split()
    if not words:
        return True
    if spot == spot.lower() and spot in JUNK:            # (c) URL residue, contraction stems, checked wrong senses
        return True
    if all(w in SW for w in words):                      # (a) only function words
        return True
    if spot == spot.lower() and len(words) <= 3 and (words[0] in SW or len(words[0]) == 1):
        return True                                      # (b) lowercase, short, starts with a function word / 1 letter
    return False


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    folder = os.path.expanduser(sys.argv[1])
    prefix = os.path.expanduser(sys.argv[2])

    files = sorted(f for f in os.listdir(folder) if f.endswith(".json"))
    if not files:
        sys.exit("No .json files in " + folder)

    sets = {}
    title = {}
    n_art = defaultdict(int)
    n_cls = defaultdict(lambda: defaultdict(int))
    per_class_counts = defaultdict(list)
    skipped = 0
    dropped_spot = defaultdict(int)

    for f in files:
        try:
            with open(os.path.join(folder, f), encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception as e:
            print("SKIP unreadable", f, e)
            skipped += 1
            continue
        label = d.get("label", "unknown")
        ids = []
        for e in d.get("entities", []):
            if e.get("rho", 0) >= RHO and e.get("link_probability", 0) >= LP:
                if bad_spot(e.get("spot", "")):
                    dropped_spot[e.get("title", "")] += 1
                    continue
                if e["id"] not in ids:
                    ids.append(e["id"])
                    title.setdefault(e["id"], e.get("title", ""))
        key = f[:-5]
        sets[key] = {"label": label, "entities": ids}
        per_class_counts[label].append(len(ids))
        for i in ids:
            n_art[i] += 1
            n_cls[i][label] += 1

    with open(prefix + "_entity_sets.json", "w", encoding="utf-8") as fh:
        json.dump(sets, fh, ensure_ascii=False)

    rows = sorted(n_art, key=lambda i: -n_art[i])
    with open(prefix + "_unique_entities.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "title", "n_articles", "n_fake", "n_real"])
        for i in rows:
            w.writerow([i, title[i], n_art[i], n_cls[i].get("fake", 0), n_cls[i].get("real", 0)])

    print("files read:", len(sets), " skipped:", skipped)
    print("annotations dropped by the false-link rule:", sum(dropped_spot.values()),
          "| entities concerned:", len(dropped_spot))
    for t, n in sorted(dropped_spot.items(), key=lambda kv: -kv[1])[:8]:
        print(f"   {t!r}: {n}")
    print("unique entities (this is the number of neighbour lookups):", len(rows))
    for lab, c in sorted(per_class_counts.items()):
        c = sorted(c)
        print(f"  {lab}: {len(c)} articles, mean {sum(c)/len(c):.1f} entities, "
              f"median {c[len(c)//2]}, zero-entity articles {sum(1 for x in c if x == 0)}")

    # shortcut check: entities appearing in >= 10 articles that are almost one class only
    nf = sum(1 for s in sets.values() if s["label"] == "fake")
    nr = sum(1 for s in sets.values() if s["label"] == "real")
    print(f"\nclass-skew check (entities in >=10 articles; base rate fake = {nf/(nf+nr):.2f}):")
    skew = []
    for i in rows:
        if n_art[i] >= 10:
            share = n_cls[i].get("fake", 0) / n_art[i]
            if share >= 0.85 or share <= 0.15:
                skew.append((i, share))
    print("  skewed entities:", len(skew), "of", sum(1 for i in rows if n_art[i] >= 10))
    for i, share in skew[:10]:
        print(f"  {title[i]!r}: {n_art[i]} articles, {share:.0%} fake")


if __name__ == "__main__":
    main()