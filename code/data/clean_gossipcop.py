"""Clean the crawled GossipCop articles and write the list of kept ids.
Usage: python clean_gossipcop.py <path to fakenewsnet_dataset/gossipcop> <output csv>
Read-only on the articles. Every rule can be switched on/off below.
"""
import sys, os, re, json, glob, csv, hashlib, collections
from urllib.parse import urlparse

ROOT, OUT = sys.argv[1], sys.argv[2]

MIN_WORDS = 50
MIN_LATIN = 0.70
KEEP_ONE_UP_TO = 3          # same-label duplicate groups of size 2..3: keep ONE copy; bigger: drop all
START_CHARS = 200
DROP_GOSSIPCOP_MENTIONS = True   # label leakage: the text names the fact-checking site
DROP_WIKIPEDIA = True            # encyclopedia pages, not news

def original_domain(url):
    m = re.search(r"web\.archive\.org/web/\d+[a-z_]*/(.*)", url or "")
    u = m.group(1) if m else (url or "")
    if "://" not in u: u = "http://" + u
    return urlparse(u).netloc.lower().split(":")[0].replace("www.", "")

def latin_share(text):
    letters = [c for c in text if c.isalpha()]
    return 0.0 if not letters else sum(ord(c) < 128 for c in letters) / len(letters)

def norm(text): return re.sub(r"\s+", " ", text).strip().lower()

arts = []
for label in ("fake", "real"):
    for f in glob.glob(os.path.join(ROOT, label, "*", "news content.json")):
        d = json.load(open(f, encoding="utf-8"))
        text = d.get("text", "") or ""
        arts.append(dict(label=label, id=os.path.basename(os.path.dirname(f)), text=text,
                         domain=original_domain(d.get("url", "")), words=len(text.split())))

def report(name, items):
    c = collections.Counter(a["label"] for a in items)
    print(f"{name:44s} fake {c['fake']:5d}  real {c['real']:5d}  total {len(items):5d}")

report("saved (a news content.json exists)", arts)
arts = [a for a in arts if a["words"] >= MIN_WORDS];                 report(f"rule 1: >= {MIN_WORDS} words", arts)
arts = [a for a in arts if latin_share(a["text"]) >= MIN_LATIN];     report("rule 2: >= 70% Latin letters", arts)

groups = collections.defaultdict(list)
for a in arts: groups[hashlib.md5(norm(a["text"]).encode()).hexdigest()].append(a)
kept, n_mixed, n_big, n_small = [], 0, 0, 0
for g in groups.values():
    if len(g) == 1: kept.append(g[0])
    elif len({a["label"] for a in g}) == 2: n_mixed += 1                 # label conflict: drop all
    elif len(g) <= KEEP_ONE_UP_TO: kept.append(sorted(g, key=lambda a: a["id"])[0]); n_small += 1
    else: n_big += 1                                                     # boilerplate: drop all
arts = kept
report("rule 3: duplicates (see below)", arts)
print(f"   groups with both labels dropped: {n_mixed} | same-label groups of 2..{KEEP_ONE_UP_TO} (one copy kept): {n_small} | bigger groups dropped: {n_big}")

pref = collections.Counter(norm(a["text"])[:START_CHARS] for a in arts)
arts = [a for a in arts if pref[norm(a["text"])[:START_CHARS]] == 1];  report("rule 4: no shared first 200 chars", arts)
if DROP_GOSSIPCOP_MENTIONS:
    arts = [a for a in arts if not re.search(r"gossip ?cop", a["text"], re.I)]; report("rule 5: no 'gossip cop' in the text", arts)
if DROP_WIKIPEDIA:
    arts = [a for a in arts if not a["domain"].endswith("wikipedia.org")];     report("rule 6: not from wikipedia.org", arts)

arts.sort(key=lambda a: (a["label"], a["id"]))
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["label", "id", "domain", "words"])
    for a in arts: w.writerow([a["label"], a["id"], a["domain"], a["words"]])
print("saved", len(arts), "ids to", OUT)