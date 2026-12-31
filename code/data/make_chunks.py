import csv, json, os, shutil, sys

K = int(sys.argv[1]) if len(sys.argv) > 1 else 4
FNN = os.path.expanduser(sys.argv[2] if len(sys.argv) > 2 else "~/Desktop/FakeNewsNet")
OUT = os.path.expanduser(sys.argv[3] if len(sys.argv) > 3 else "~/Desktop/gossipcop_crawl")

if os.path.exists(OUT):
    sys.exit("STOP: %s already exists. Move or delete it first (nothing was changed)." % OUT)

limit = sys.maxsize
while True:
    try:
        csv.field_size_limit(limit)
        break
    except OverflowError:
        limit = int(limit / 10)

chunks = {k: {} for k in range(1, K + 1)}
fields = {}
for label in ("fake", "real"):
    path = os.path.join(FNN, "dataset", "gossipcop_%s.csv" % label)
    with open(path, encoding="UTF-8", newline="") as f:
        reader = csv.DictReader(f)
        fields[label] = reader.fieldnames
        rows = list(reader)
    for k in chunks:
        chunks[k][label] = []
    for i, row in enumerate(rows):
        chunks[(i % K) + 1][label].append(row)
    print(label, "rows:", len(rows))

ignore = shutil.ignore_patterns("fakenewsnet_dataset", "*.log", "*.out", "*.bak", "__pycache__")
for k in chunks:
    base = os.path.join(OUT, "chunk_%d" % k)
    shutil.copytree(os.path.join(FNN, "code"), os.path.join(base, "code"), ignore=ignore)
    os.makedirs(os.path.join(base, "dataset"))
    for label in ("fake", "real"):
        with open(os.path.join(base, "dataset", "gossipcop_%s.csv" % label), "w",
                  encoding="UTF-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields[label])
            w.writeheader()
            w.writerows(chunks[k][label])
    config = {
        "dump_location": "fakenewsnet_dataset",
        "dataset_dir": "../dataset",
        "tweet_keys_file": "resources/tweet_keys_file.json",
        "num_process": 4,
        "num_twitter_keys": 1,
        "data_collection_choice": [
            {"news_source": "gossipcop", "label": "fake"},
            {"news_source": "gossipcop", "label": "real"},
        ],
        "data_features_to_collect": ["news_articles"],
    }
    with open(os.path.join(base, "code", "config.json"), "w") as f:
        json.dump(config, f, indent=2)
    print("chunk_%d: fake=%d real=%d" % (k, len(chunks[k]["fake"]), len(chunks[k]["real"])))
print("Done. Folders are in", OUT)
