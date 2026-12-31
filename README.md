# KAPALM: Knowledge Graph Enhanced Language Model for Fake News Detection

A student implementation of **KAPALM** (Ma et al., Findings of EMNLP 2023), with an interactive demonstration of the model, our graphs and our results.

News articles are full of named entities. KAPALM looks not only at the text but also at **how those entities are related**, using a knowledge graph built from Wikidata.

## Interactive demonstration

**[▶ Open the live demo](https://miraaaaaaP.github.io/KAPALM/)**

[![Architecture walkthrough: pruning the knowledge graph](docs/images/architecture.png)](https://miraaaaaaP.github.io/KAPALM/)

Follow one article through the eight steps of the model, drag the graph nodes, switch between PolitiFact and GossipCop, and explore our results.

<details>
<summary><b>Preview: our graphs before and after pruning</b></summary>

![Full graph G next to pruned graph G′](docs/images/graphs.png)

</details>

To run it offline, download [`docs/index.html`](docs/index.html) and open it in a web browser.

The code shown inside the demonstration is simplified to explain the logic.

## Data

We use the PolitiFact and GossipCop sets of [FakeNewsNet](https://github.com/KaiDMML/FakeNewsNet) (Shu et al.), where the real / fake labels come from those two fact-checking sources. We crawled the article texts ourselves. Some could not be collected, so our sets are smaller than the paper's.

| Dataset | Real | Fake | Total | Paper's total |
|---|---|---|---|---|
| PolitiFact | 154 | 264 | 418 | 813 |
| GossipCop | 9,525 | 2,461 | 11,986 | 14,129 |

Entities are linked with [TagMe](https://tagme.d4science.org/tagme/), and their neighbours come from [Wikidata](https://www.wikidata.org/).

Article texts are not included in this repository.

Dataset reference: Kai Shu, Deepak Mahudeswaran, Suhang Wang, Dongwon Lee, Huan Liu. *FakeNewsNet: A Data Repository with News Content, Social Context and Spatiotemporal Information for Studying Fake News on Social Media.* [arXiv:1809.01286](https://arxiv.org/abs/1809.01286)

## How it works

```
                ┌─ BERT + adapters ─────────────────────────── h ─┐
article text ───┤                                                 ├─ concat ─ MLP ─ fake / real
                └─ TagMe entities ─ Wikidata graph G ─┬─ GAT ── a ─┤
                                                      └─ prune → G′ ─ attention pooling ── s ─┘
```

| Vector | Source | What it captures |
|---|---|---|
| `h` | BERT-base with trainable adapters | The wording of the article |
| `a` | 2-layer graph attention network on the full graph `G`, read at the interaction node | Global graph context |
| `s` | Attention pooling over the pruned graph `G′`, queried by `h` | The most relevant entities and neighbours |

`G` contains an interaction node (the article), its entities and up to 50 Wikidata neighbours per entity. `G′` keeps only the neighbours shared by at least two entities.

## Results

### PolitiFact (418 articles)

F1 of the fake class, mean ± standard deviation over 5 folds, one seed.

| Model | F1 |
|---|---|
| Always answer "fake" | 0.773 |
| Entity count only | 0.835 |
| Full model, frozen BERT | 0.890 ± 0.034 |
| **Full KAPALM (h + a + s), adapters** | **0.917 ± 0.040** |
| Without attention pooling (h + a) | 0.920 ± 0.028 |
| Without interaction node (h + s) | 0.919 ± 0.038 |
| Text only (h), adapters | 0.922 ± 0.041 |
| TF-IDF + logistic regression | 0.930 ± 0.019 |
| Full model, full BERT fine-tuning | 0.934 ± 0.019 |

The paper reports 0.913 for KAPALM on PolitiFact.

**What this does and does not show**

- The pipeline runs end to end and reaches a level similar to the paper's. The two scores are not directly comparable, because our dataset is smaller (418 vs. 813 articles) and has a different class balance.
- We could not detect any benefit from the graph branches. Text alone, and even word counts, do as well as the full model.
- The paper's ablation drops did not reproduce on our data.
- The classes appear to differ in period and type of text, so the model may be learning these differences rather than truthfulness.

### GossipCop (11,986 articles, 21% fake)

GossipCop is **not completed**, because building the graphs took very long and we reached the free compute limit. Only first runs with a frozen text vector were done (learning rate 1e-4 and 5 epochs, against 1e-5 and up to 40 epochs in the paper). Adapters, graph attention, ablations and few-shot were not trained on it.

| Model | F1 |
|---|---|
| Always answer "fake" | 0.341 |
| Frozen text vector (h) | 0.473 ± 0.023 |
| Frozen text vector + pooling (h + s) | 0.497 ± 0.031 |

## Pipeline

The work is done in Google Colab notebooks, run in order, exchanging files through a shared Drive folder.

| Notebook | Purpose |
|---|---|
| 00 | Entity extraction with TagMe, first tests |
| 01 | Graph of one article and coarse GAT |
| 02 | Wikidata neighbours, graph `G` for every article |
| 03 | Pruning `G` into `G′` |
| 04 | Train / validation / test splits |
| 05 | Sanity baselines |
| 06 | BERT vectors of the node names |
| 07 | First version of the text branch (replaced by 10) |
| 08 | Attention pooling branch |
| 09 | Classifier and training loop |
| 10 | Full model with adapters on PolitiFact: ablations, few-shot, comparisons, new-article tests |

## Limitations

- **This is not a fact checker or a reliable detector for new articles.** On two outside articles, the score changed with the part of the text read, and the five models disagreed.
- The model reads at most 512 tokens of each article.
- Results use one seed, and PolitiFact test folds are small (about 76 articles).
- Some settings are not specified in the paper, so we chose them ourselves.

## Reference

Jing Ma, Chen Chen, Chunyan Hou, Xiaojie Yuan. *KAPALM: Knowledge grAPh enhAnced Language Model for Fake News Detection.* Findings of the Association for Computational Linguistics: EMNLP 2023, pp. 3999–4009. [doi:10.18653/v1/2023.findings-emnlp.263](https://doi.org/10.18653/v1/2023.findings-emnlp.263)

This repository is an independent student implementation and is not affiliated with the paper's authors.
