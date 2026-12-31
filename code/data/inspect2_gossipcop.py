"""Second read-only inspection of GossipCop (changes nothing).
Usage: python inspect2_gossipcop.py <path to fakenewsnet_dataset/gossipcop> <clean_ids.csv>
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
def show(t, n=130): return re.sub(r"\s+", " ", t)[:n]

kept = {(r["label"], r["id"]) for r in csv.DictReader(open(IDS, encoding="utf-8"))}
arts = []
for label in ("fake", "real"):
    for f in glob.glob(os.path.join(ROOT, label, "*", "news content.json")):
        d = json.load(open(f, encoding="utf-8"))
        text = d.get("text", "") or ""
        aid = os.path.basename(os.path.dirname(f))
        arts.append(dict(label=label, id=aid, text=text, words=len(text.split()),
                         domain=original_domain(d.get("url", "")), kept=(label, aid) in kept))

print("=== 1. repeated texts: group sizes (all saved articles with >= 50 words) ===")
groups = collections.defaultdict(list)
for a in arts:
    if a["words"] >= 50: groups[hashlib.md5(norm(a["text"]).encode()).hexdigest()].append(a)
rep = [g for g in groups.values() if len(g) > 1]
bins = [("2", 2, 2), ("3", 3, 3), ("4-5", 4, 5), ("6-10", 6, 10), ("11+", 11, 10**9)]
for name, lo, hi in bins:
    gs = [g for g in rep if lo <= len(g) <= hi]
    c = collections.Counter(a["label"] for g in gs for a in g)
    print(f"size {name:5s}: {len(gs):5d} groups | articles fake {c['fake']:5d} real {c['real']:5d}")
mixed = [g for g in rep if len({a['label'] for a in g}) == 2]
print(f"groups with BOTH labels: {len(mixed)} ({sum(len(g) for g in mixed)} articles)")

print("\n=== 2. examples of groups of size 2-3 (same label) ===")
small = [g for g in rep if 2 <= len(g) <= 3 and len({a['label'] for a in g}) == 1]
for g in small[:8]:
    print(f"{g[0]['label']} x{len(g)} | {', '.join(a['domain'] for a in g)} | {show(g[0]['text'])}")

print("\n=== 3. 'gossip cop' versus 'fact check' in KEPT articles ===")
gc = re.compile(r"gossip ?cop", re.I); fc = re.compile(r"fact[- ]check", re.I)
for label in ("fake", "real"):
    ks = [a for a in arts if a["kept"] and a["label"] == label]
    print(f"{label}: gossip cop {sum(bool(gc.search(a['text'])) for a in ks)}"
          f" | fact check {sum(bool(fc.search(a['text'])) for a in ks)} | of {len(ks)}")
print("contexts of 'gossip cop' in kept FAKE articles:")
n = 0
for a in arts:
    if a["kept"] and a["label"] == "fake":
        m = gc.search(a["text"])
        if m:
            s = a["text"][max(0, m.start() - 80): m.end() + 80]
            print(f"  [{a['domain']}] ...{re.sub(chr(10), ' ', s)}...")
            n += 1
            if n == 8: break

print("\n=== 4. short and non-news candidates among KEPT ===")
for label in ("fake", "real"):
    ks = [a for a in arts if a["kept"] and a["label"] == label]
    print(f"{label}: < 100 words {sum(a['words'] < 100 for a in ks)} | "
          f"< 150 words {sum(a['words'] < 150 for a in ks)} | "
          f"wikipedia {sum(a['domain'].endswith('wikipedia.org') for a in ks)} | of {len(ks)}")

print("\n=== 5. fake share inside the 12 biggest KEPT domains ===")
ks = [a for a in arts if a["kept"]]
tot = collections.Counter(a["domain"] for a in ks)
fk = collections.Counter(a["domain"] for a in ks if a["label"] == "fake")
for dom, n in tot.most_common(12):
    print(f"{n:5d} articles | {100*fk[dom]/n:5.1f}% fake | {dom}")
print(f"overall fake share: {100*sum(fk.values())/len(ks):.1f}%")