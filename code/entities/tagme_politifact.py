"""Run TagMe on the cleaned articles and save the entities.

Usage:
    export TAGME_TOKEN=...      (in the terminal, never in this file)
    python tagme_politifact.py <fakenewsnet_dataset/politifact> <clean_ids.csv> <output folder> [limit]

Saves one JSON file per article, with EVERY entity above RHO_FLOOR.
The threshold (0.15) is applied later, when the graphs are built.
Safe to stop and restart: articles that already have a file are skipped.
"""
import sys, os, csv, json, time, requests

ROOT, IDS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else None

TOKEN = os.environ["TAGME_TOKEN"].strip()
URL = "https://tagme.d4science.org/tagme/tag"
PIECE_WORDS = 300       # words per call
RHO_FLOOR = 0.05        # keep everything above this; threshold comes later
MAX_PIECES = None       # e.g. 5 to read only the first 1500 words; None = all


def tagme(text, retries=4):
    params = {"text": text, "lang": "en", "gcube-token": TOKEN}
    for attempt in range(retries):
        try:
            r = requests.get(URL, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()["annotations"]
            if r.status_code == 401:
                sys.exit("401: the token is wrong")
            if r.status_code == 400:
                return []                       # bad request, e.g. empty text
            print("   status", r.status_code, "- retrying", flush=True)
        except requests.RequestException as e:
            print("   network error:", type(e).__name__, "- retrying", flush=True)
        time.sleep(2 ** (attempt + 1))          # 2, 4, 8, 16 seconds
    return None                                 # gave up


def split_text(text, size=PIECE_WORDS):
    words = text.split()
    pieces = [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    return pieces[:MAX_PIECES] if MAX_PIECES else pieces


def entities_for_article(text):
    best = {}                                   # Wikipedia page id -> best annotation
    pieces = split_text(text)
    for piece in pieces:
        ann = tagme(piece)
        if ann is None:
            return None, len(pieces)            # a piece failed: do not save a partial result
        for a in ann:
            if "id" not in a or "rho" not in a or a["rho"] < RHO_FLOOR:
                continue                        # incomplete or weak annotation
            if a["id"] not in best or a["rho"] > best[a["id"]]["rho"]:
                best[a["id"]] = a
    ents = [{"id": a["id"], "title": a.get("title", ""), "spot": a.get("spot", ""),
             "rho": round(a["rho"], 4),
             "link_probability": round(a.get("link_probability", 0.0), 4)}
            for a in sorted(best.values(), key=lambda a: -a["rho"])]
    return ents, len(pieces)


os.makedirs(OUT, exist_ok=True)
rows = list(csv.DictReader(open(IDS, encoding="utf-8")))
if LIMIT:
    rows = rows[:LIMIT]

t_start = time.time()
done = skipped = failed = 0
for i, r in enumerate(rows, 1):
    out_file = os.path.join(OUT, f"{r['label']}_{r['id']}.json")
    if os.path.exists(out_file):
        skipped += 1
        continue
    src = os.path.join(ROOT, r["label"], r["id"], "news content.json")
    text = json.load(open(src, encoding="utf-8")).get("text", "")
    ents, n_pieces = entities_for_article(text)
    if ents is None:
        failed += 1
        print(f"FAILED {r['label']}/{r['id']} (will be retried at the next run)", flush=True)
        continue
    json.dump({"label": r["label"], "id": r["id"], "n_pieces": n_pieces,
               "entities": ents}, open(out_file, "w", encoding="utf-8"))
    done += 1
    if done % 10 == 0:
        mins = (time.time() - t_start) / 60
        print(f"{i}/{len(rows)} articles | done {done} skipped {skipped} failed {failed} | {mins:.1f} min", flush=True)

print(f"Finished. done {done}, skipped {skipped}, failed {failed}, "
      f"{(time.time() - t_start) / 60:.1f} min")