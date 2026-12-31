"""Read-only statistics on the saved TagMe entity files.
Usage: python tagme_stats.py <entities folder> [N newest files, to measure the last run]
"""
import sys, os, json, glob, statistics, collections

FOLDER = sys.argv[1]
N_NEWEST = int(sys.argv[2]) if len(sys.argv) > 2 else None
RHO, LP = 0.15, 0.02

files = sorted(glob.glob(os.path.join(FOLDER, "*.json")), key=os.path.getmtime)
arts = [json.load(open(f, encoding="utf-8")) for f in files]
print("files:", len(arts), "| total pieces (= TagMe calls):", sum(a["n_pieces"] for a in arts),
      "| mean pieces per article: %.2f" % (sum(a["n_pieces"] for a in arts) / len(arts)))
if N_NEWEST:
    print(f"pieces in the newest {N_NEWEST} files:", sum(a["n_pieces"] for a in arts[-N_NEWEST:]))

def keep_rho(a): return [e for e in a["entities"] if e["rho"] >= RHO]
def keep_rule(a): return [e for e in a["entities"] if e["rho"] >= RHO and e["link_probability"] >= LP]

for label in ("fake", "real"):
    A = [a for a in arts if a["label"] == label]
    if not A: continue
    print(f"\n=== {label}: {len(A)} articles ===")
    for name, f in (("all saved (rho>=0.05)", lambda a: a["entities"]), ("rho>=0.15", keep_rho),
                    ("rho>=0.15 and link_prob>=0.02", keep_rule)):
        n = [len(f(a)) for a in A]
        print(f"{name:32s} mean {statistics.mean(n):5.1f} | median {statistics.median(n):5.1f} | articles with 0 entities: {sum(x == 0 for x in n)}")
    c = collections.Counter(e["title"] for a in A for e in keep_rule(a))
    print("most frequent entities (rule):", "; ".join(f"{t} ({k})" for t, k in c.most_common(10)))