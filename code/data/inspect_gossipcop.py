"""Read-only inspection of the crawled GossipCop articles (changes nothing).
Usage: python inspect_gossipcop.py <path to fakenewsnet_dataset/gossipcop> <clean_ids.csv>
"""
import sys, os, re, json, csv, glob, hashlib, collections
from urllib.parse import urlparse

ROOT, IDS = sys.argv[1], sys.argv[2]

def original_domain(url):
    m = re.search(r"web\.archive\.org/web/\d+[a-z_]*/(.*)", url or "")
    u = m.group(1) if m else (url or "")
    if "://" not in u: u = "http://" + u
    return urlparse(u).netloc.lower().split(":")[0].replace("www.", "")

def norm(t): return re.sub(r"\s+", " ", t).strip().lower()
def show(t, n=100): return re.sub(r"\s+", " ", t)[:n]

kept = {(r["label"], r["id"]) for r in csv.DictReader(open(IDS, encoding="utf-8"))}
arts = []
for label in ("fake", "real"):
    for f in glob.glob(os.path.join(ROOT, label, "*", "news content.json")):
        d = json.load(open(f, encoding="utf-8"))
        text = d.get("text", "") or ""
        aid = os.path.basename(os.path.dirname(f))
        arts.append(dict(label=label, id=aid, text=text, words=len(text.split()),
                         domain=original_domain(d.get("url", "")), kept=(label, aid) in kept))
print("loaded", len(arts), "articles;", sum(a["kept"] for a in arts), "kept\n")

print("=== A. most repeated FULL texts (all saved articles with >= 50 words) ===")
groups = collections.defaultdict(list)
for a in arts:
    if a["words"] >= 50: groups[hashlib.md5(norm(a["text"]).encode()).hexdigest()].append(a)
for g in sorted(groups.values(), key=len, reverse=True)[:10]:
    if len(g) < 2: break
    c = collections.Counter(a["label"] for a in g)
    print(f"{len(g):4d} copies  fake {c['fake']} real {c['real']} | {show(g[0]['text'])}")

print("\n=== B. most repeated first-200-character openings (kept articles) ===")
pre = collections.defaultdict(list)
for a in arts:
    if a["kept"]: pre[norm(a["text"])[:200]].append(a)
for k, g in sorted(pre.items(), key=lambda kv: -len(kv[1]))[:5]:
    if len(g) < 2: break
    print(f"{len(g):4d} articles | {k[:100]}")

for label in ("fake", "real"):
    print(f"\n=== C. 15 shortest KEPT {label} articles ===")
    ks = sorted([a for a in arts if a["kept"] and a["label"] == label], key=lambda a: a["words"])
    for a in ks[:15]:
        print(f"{a['words']:4d} w | {a['id']} | {show(a['text'])}")

for label in ("fake", "real"):
    ks = [a for a in arts if a["kept"] and a["label"] == label]
    print(f"\n=== D. top 12 domains, KEPT {label} (of {len(ks)}) ===")
    for dom, n in collections.Counter(a["domain"] for a in ks).most_common(12):
        print(f"{n:5d} {100*n/len(ks):5.1f}%  {dom}")

print("\n=== E. kept articles mentioning the labelling site or fact-check words ===")
pat = re.compile(r"gossip ?cop|fact[- ]check", re.I)
for label in ("fake", "real"):
    ks = [a for a in arts if a["kept"] and a["label"] == label]
    n = sum(bool(pat.search(a["text"])) for a in ks)
    print(f"{label}: {n} of {len(ks)} ({100*n/len(ks):.1f}%)")