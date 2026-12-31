# **Methods log**

This file lists, in order, what we did to reproduce the KAPALM model (Ma, Chen, Hou, Yuan, EMNLP Findings 2023\) and why. For each choice it says whether it comes from the paper or is ours, and what it gave. The longer explanation of each step is in "KAPALM — Project Notes".

**Tags used in the tables**

* **Paper**: the paper says it.  
* **Ours**: the paper does not say it, so we chose it.  
* **Measured**: a number we counted in our own data.  
* **Not verified**: we believe it but did not check it.

  ## **Words used in this file**

| Word | Meaning |
| :---- | :---- |
| **PolitiFact, GossipCop** | the two datasets of fake and real news articles (political news; celebrity news) |
| **Entity** | a person, place or thing named in an article (for example "Barack Obama") |
| **TagMe** | a web service that finds entities in a text and links each to a Wikipedia page |
| **Wikidata** | a large public knowledge graph; each entity has "neighbours" (facts linked to it) |
| **G** | the graph of one article: one extra "interaction node", linked to every entity, and each entity linked to its neighbours |
| **G′ (pruned graph)** | G without the neighbours that touch only one entity |
| **h, a, s** | three vectors (lists of 768 numbers) for one article: h from its text, a from the graph G, s from the pruned graph G′ |
| **Adapters** | small extra layers added inside BERT; only they are trained, BERT itself stays frozen |
| **Model variants** | **h** \= text only; **hs** \= text \+ pooling (s); **ha** \= text \+ graph attention (a); **has** \= the full model |
| **F1 of the fake class** | a score from 0 to 1 that combines how many fake articles are found and how many "fake" predictions are right |
| **Always fake** | a trivial model that says "fake" for every article; its F1 is the score any model must beat |
| **Fold, 5-fold cross-validation** | the articles are cut into 5 parts; each part is used once as the test set while the model trains on the others |
| **Spread (±)** | the standard deviation of the 5 fold scores: how much the score changes from one fold to another |
| **Few-shot (k)** | training with only k articles per run (k \= 2, 4, 8, 16, 100), tested on all the others |

  ## **1\. Choices, in the order of the pipeline**

  ### **Data and cleaning**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 1 | Use the article texts we crawled ourselves, not the Kaggle versions | the Kaggle versions are older and smaller |  | Ours |
| 2 | Scope: build the model as in the paper. The paper gives no data, article list or experiment list, so everything else is our choice |  |  | Ours |
| 3 | PolitiFact cleaning: keep articles of at least 50 words and at least 70% Latin letters; remove identical texts; remove articles with the same first 200 characters; remove politifact.com pages | invalid pages, copies, and pages that contain the verdict ("Mostly False") and so reveal the label | 624 → 418 articles (264 fake, 154 real) | Ours, Measured |
| 4 | GossipCop cleaning: the same first four rules; identical texts with different labels are all removed; 2–3 copies with the same label keep one; 4 or more copies are all removed; remove articles that mention "Gossip Cop" (they reveal the verdict) and wikipedia.org pages | the same text must not be in both training and test; label leaks | 16,557 → 11,987 articles | Ours, Measured |
| 5 | Remove one article (real/gossipcop-874695) | TagMe never answered for it, cause unknown | final GossipCop: 11,986 articles (2,461 fake, 9,525 real) | Ours |

  ### **Finding entities (TagMe)**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 6 | Send the article to TagMe in pieces of 300 words and save every answer with score at least 0.05 | TagMe works best on short texts; saving the answers means we never call it again | PolitiFact 1,865 pieces; GossipCop 28,683 | Ours |
| 7 | Keep an entity if its score `rho` is at least 0.15 and its `link_probability` is at least 0.02 | TagMe's documentation suggests rho between 0.1 and 0.3; we tuned the values by hand on 2 articles |  | Ours |
| 8 | Do not raise the `link_probability` threshold | wrong links have high values (0.75 and 1.0), so a higher threshold would remove good entities first | at 0.1 we would lose 5 entities per article | Measured |
| 9 | False-link rule: drop links made only of stopwords; drop lowercase links of 3 words or fewer that start with a stopword or one letter; drop a short list of junk links (https, www, pieces of "wasn't", and 4 wrong-sense links found by eye). The same rule is used on both datasets | TagMe links ordinary phrases such as "so you" or "the city" to unrelated pages | PolitiFact 7,920 → 7,755 unique entities; GossipCop 59,966 unique entities. Only the 60 most frequent wrong links were read, so the true error rate is unknown | Ours |
| 10 | Run TagMe on GossipCop as 4 processes in parallel; raise the timeout from 12 to 30 seconds for the last passes | one process would have taken about 41 hours | 11,986 of 11,987 articles done | Ours, Measured |

  ### **Graphs**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 11 | Knowledge graph \= Wikidata; neighbours \= the outgoing facts of an entity that point to another item; the graph is treated as undirected | the paper does not name its knowledge graph (it mentions Freebase and Wikidata only as examples). Its Figure 1 draws plain lines without arrows | 7,698 of 7,755 PolitiFact entities exist in Wikidata | Ours |
| 12 | Entities that have no Wikidata item are dropped from the graphs | nothing to link them to | PolitiFact 0.4% of article–entity pairs; GossipCop about 2.5% | Ours, Measured |
| 13 | Keep at most 50 neighbours per entity, chosen in this order: neighbours that are also entities of the article, then neighbours shared by more entities, then more distinct properties, then the lower id | keeps graphs small | the cap applies to 23% of PolitiFact entities and to 386 of 418 articles, so our G is not the paper's full G | Ours, Measured |
| 14 | Pruning: remove the neighbours that have only one connection in G. Entities and the interaction node are never removed | paper section 3.2.1 | PolitiFact, average nodes per article: fake 444 → 76, real 1,085 → 217; about 88% of neighbours removed | Paper, Measured |
| 15 | Keep generic neighbours (encyclopedias, "human", "United States") in G′ | the paper has no filter for them | 11 of the 15 most common surviving neighbours are encyclopedias; their effect was not tested | Ours |
| 16 | An article with no entity gets a graph made only of the interaction node, and its pooling vector s is set to zero | the paper does not cover this | 2 articles in PolitiFact, 14 in GossipCop | Ours |
| 17 | Name of a node: an entity uses its Wikipedia title; a neighbour uses its English Wikidata label, else the language-neutral label, else another language, else its id | the model reads node names as text | 38 of 6,030 kept PolitiFact neighbours had no English label | Ours |
| 18 | Node vectors: each node name is turned into a vector once, with plain frozen BERT (`bert-base-uncased`, first token, names cut at 32 tokens, no adapters). The interaction node is not stored: its vector is the article vector h | one table shared by both graph branches. The paper only says a pre-trained language model initialises the nodes | PolitiFact 12,679 nodes for G′ and 70,773 for all of G; GossipCop 81,942 for G′ | Ours |
| 19 | The table of vectors for all nodes of the GossipCop graph G was not built | fetching the names from Wikidata is slow: 49,931 names took about 98 minutes for PolitiFact, and GossipCop is much larger |  | Measured |

  ### **Splits and protocol**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 20 | Full-scale setting: 10% of the articles as validation, 5-fold cross-validation on the rest. We keep the class share in every part (stratified), use seed 42, and save the split once so every model uses the same one | paper protocol, plus our stratification | PolitiFact: validation 42 articles, folds of 75–76. GossipCop: validation 1,199, folds of about 2,157 | Paper, Ours |
| 21 | Few-shot setting: k training articles and k validation articles drawn at random, all other articles as test; 10 draws; the best and the worst draw are dropped before averaging. If the k training articles are all of one class we draw again | paper protocol, plus our redraw rule | redraws needed: PolitiFact 5 (k=2) and 1 (k=4); GossipCop 21, 5, 1 (k=2, 4, 8\) | Paper, Ours |
| 22 | In few-shot, the validation part may contain only one class; the best epoch is chosen with the validation loss (it is defined with one class, F1 is not) | tiny validation sets | one-class validation sets out of 10 draws: PolitiFact 3 (k=2) and 3 (k=4); GossipCop 5, 3, 1 (k=2, 4, 8\) | Ours, Measured |
| 23 | Near-copies of an article are left in the data | a copy only matters if it falls on both sides of a split | about 1% of GossipCop articles, 1 pair in PolitiFact | Ours, Measured |
| 24 | Score \= F1 of the fake class (fake is the positive class). We also keep accuracy and macro F1 | the paper uses F1 of the fake class; with 63% fake articles, predicting "fake" is rewarded |  | Paper, Ours |
| 25 | Smaller GossipCop subsets (the first N articles of one fixed random order, keeping the same fold assignment) | in case the full set is too slow to train | files for 6,000 and 11,986 articles | Ours |

  ### **Model and training**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 26 | Article vector h \= first-token vector of `bert-base-uncased`; texts cut at 512 tokens | the paper gives neither | 50.5% of PolitiFact articles are longer and get cut | Ours, Measured |
| 27 | Adapters: one in every BERT layer, after the feed-forward part; inner size 48; the last projection starts at zero so training starts from plain BERT; BERT stays frozen | the paper gives the formula (Eq. 1\) but not the place or the size | 894,528 adapter numbers trained, 109,482,240 frozen | Paper, Ours |
| 28 | Graph attention network (coarse branch) on the full graph G: 2 layers, 4 heads of size 128 joined, then the mean of the heads in layer 2 (output 768), dropout 0.2, edges in both directions plus self-loops. The interaction node starts from h | the paper gives no number of layers, heads or sizes; with one layer the interaction node would never see the neighbours | 1,974,528 numbers trained | Ours |
| 29 | Attentive pooling (fine branch) on G′: h is the question, the node vectors are the keys and values, 2 heads of size 384; no extra layer, no shortcut, no normalisation | paper Eqs. 3 and 4 give the formula; the rest is our reading of its Figure 2 | 1,771,776 numbers trained | Paper, Ours |
| 30 | The graph attention and the pooling are trained together with the text branch and the classifier, with one loss | the paper trains one model. Our first attempt, a separate graph attention per fold, put vectors in different spaces and leaked test labels into training |  | Ours |
| 31 | Classifier: z \= \[h, a, s\] (2,304 numbers) → 200 units → 2 outputs, dropout 0.2. Loss \= average cross-entropy \+ 0.00001 × sum of squared weights | hidden size 200 and dropout 0.2 are in the paper; the paper's loss (Eq. 7\) has an L2 term with an unknown coefficient and sums over the training set |  | Paper, Ours |
| 32 | Adam optimiser, learning rate 1e-5 for every trained layer, batches of 10 articles, seed 42, one seed only | learning rate and batch size are from the paper; the full-scale protocol has no repeated seeds | with 1e-4 the best epoch is 2–4 and the model overfits; with 1e-5 it is 16–20 | Paper, Ours, Measured |
| 33 | At most 40 epochs; stop after 8 epochs without improvement of the validation loss; keep the best epoch; use the test fold once, at the end | the paper gives no number of epochs | the frozen text-only head needed 61–74 epochs (limit 80\) | Ours, Measured |
| 34 | Half-precision numbers for the text branch only | speed and memory | peak memory 4.6 GB | Ours |
| 35 | The paper's ablations read as: "without pooling" \= variant ha; "without interaction node" \= variant hs | the paper gives no more detail |  | Ours |
| 36 | Full fine-tuning (all BERT weights trained) with the same loss, including the L2 term on all BERT weights | paper Table 4 variant | the L2 term pulls BERT weights towards zero; its effect was not tested | Paper, Ours, Not verified |
| 37 | Pruned graph in both branches (the graph attention also reads G′) | paper Table 5 variant |  | Paper |

  ### **Extra tests (not in the paper)**

| \# | Choice | Why | Result | Tag |
| :---- | :---- | :---- | :---- | :---- |
| 38 | Simple baselines: always fake; random with the class share; logistic regression on the number of entities, on the size of G, on the size of G′ (normal and class-balanced) | show how much the size of an article alone explains | section 2 | Ours |
| 39 | Word-count baseline: TF-IDF word counts of the first 400 words \+ logistic regression, penalty chosen among 0.1, 1, 10, 100, same folds | tests whether the words alone explain the score | 0.930 ± 0.019 | Ours, Measured |
| 40 | Predictions on new articles use only the text vector h and the average of the five fold models; texts cut at 512 tokens; extra tests with blocks of 250 words, the first N words, and one word replaced | the graph would need TagMe and Wikidata for every new article | tokenisation identical to training on 10 articles; recomputed fold-0 F1 equals the saved 0.922 | Ours, Measured |
| 41 | Verdict words: below 35% "likely real", above 75% "likely fake", in between "undecided" | readable output; the cut points are near the average predicted probability of real (0.33) and fake (0.85) held-out articles | not tuned | Ours |

  ## **2\. Results (F1 of the fake class, average ± spread over 5 folds)**

  ### **PolitiFact, 418 articles. Always fake \= 0.773**

| Model | Setting | F1 fake |
| :---- | :---- | :---- |
| Random with the class share |  | 0.580 ± 0.008 |
| Logistic regression: entity count / size of G / size of G′ |  | 0.835 / 0.816 / 0.822 |
| Same, class-balanced |  | 0.784 / 0.757 / 0.722 |
| **Word counts (TF-IDF \+ logistic regression)** | folds: 0.906, 0.95, 0.94, 0.915, 0.94 | **0.930 ± 0.019** |
| Frozen BERT, text only (h) | learning rate 1e-4, 5 epochs | 0.913 ± 0.026 |
| Frozen BERT, text \+ pooling (hs) | learning rate 1e-5 | 0.892 ± 0.024 |
| Frozen BERT, full model (has) | learning rate 1e-5 (with 1e-4: 0.881 ± 0.038) | 0.890 ± 0.034 |
| Adapters, text only (h) |  | 0.922 ± 0.041 |
| Adapters, without pooling (ha) |  | 0.920 ± 0.028 |
| Adapters, without interaction node (hs) |  | 0.919 ± 0.038 |
| **Adapters, full model (has)** | folds: 0.904, 0.931, 0.900, 0.872, 0.979 | **0.917 ± 0.040** |
| Adapters, full model, new layers at 1e-4 |  | 0.906 ± 0.027 |
| Adapters, full model, pruned graph in both branches |  | 0.920 ± 0.041 |
| Full fine-tuning of BERT, full model |  | 0.934 ± 0.019 |

  ### **PolitiFact, few-shot (full model; average of 10 draws without the best and the worst)**

| k | 2 | 4 | 8 | 16 | 100 |
| :---- | :---- | :---- | :---- | :---- | :---- |
| Ours | 0.383 | 0.762 | 0.759 | 0.758 | 0.891 (spread 0.013) |
| Always fake (ours) | 0.775 | 0.773 | 0.773 | 0.773 | 0.784 |
| Paper, KAPALM | 52.78 | 52.66 | 55.49 | 71.74 | 85.77 |

  ### **GossipCop, 11,986 articles. Always fake \= 0.341**

| Model | F1 fake |
| :---- | :---- |
| Logistic regression on sizes, normal | 0.000 (it says "real" for every article) |
| Same, class-balanced: entities / size of G / size of G′ | 0.337 / 0.337 / 0.302 |
| Frozen text vector, text only (h), learning rate 1e-4, 5 epochs | 0.473 ± 0.023 |
| Frozen text vector \+ pooling (hs) | 0.497 ± 0.031 |
| Control with shuffled labels (hs, subset) | 0.000, accuracy 0.791: it learns nothing from noise |

Adapters, graph attention, ablations and few-shot have not been trained on GossipCop.

### **Tests on new articles (text branch only)**

| Test | Result |
| :---- | :---- |
| Held-out articles (the five test folds) | average predicted probability of "fake": 0.33 for real articles and 0.85 for fake ones; AUC 0.93; article length alone gives AUC 0.40, so length does not explain it |
| BBC analysis article, 847 words (1,061 tokens, cut at 512\) | 37%, "undecided". The five fold models give 41, 53, 30, 40, 20 (a spread of about 32 points); blocks of the article give 28, 69, 92%; the first 60–350 words give 11–30% |
| CNBC business article, 448 words | 62%, "undecided". The five models give 48, 71, 69, 64, 58 (spread 22 points); blocks give 64% and 84% |
| Replace "Trump" by "the president" in the BBC article | 37% → 30% (6 points); one article and no control: inconclusive |

## **3\. Main runs**

| What | Result |
| :---- | :---- |
| Clean PolitiFact | 418 articles |
| TagMe on PolitiFact (one run stopped at 173 articles because of an answer without a title; fixed, then rerun) | 418 articles, 1,560 calls in 134.1 min, 151 timeouts, 0 failed |
| TagMe on GossipCop, 4 parallel processes (a wifi outage slowed one period to 4.4 articles/min per process); 4 more launches for the missing ones | 11,986 of 11,987 saved |
| Entity sets after the false-link rule | PolitiFact 7,755 unique entities (21.5 per fake article, 67.3 per real); GossipCop 59,966 (22.3 and 25.2); 63,920 neighbour look-ups in total, 3,801 shared by both datasets |
| Neighbours and graphs G | PolitiFact: neighbours for 7,698 entities, 418 graphs (fake mean 443.7 nodes, real 1,085.3). GossipCop: 59,321 entities with a Wikidata item, 11,986 graphs |
| Pruning to G′ | all checks pass; no G′ in more than one piece; 6,030 distinct neighbours kept in PolitiFact |
| Splits and baselines | all checks pass; ids in the split files equal the ids of the G′ files (418 and 11,986) |
| Node vectors | PolitiFact 12,679 × 768 (G′) and 70,773 × 768 (all of G); GossipCop 81,942 × 768 (G′); encoding the same names twice differs by about 1e-5 |
| Names for all nodes of PolitiFact's G | 63,075 neighbours; 13,144 already named; 49,931 fetched in about 98 min; sources: English 48,661, reused 13,144, language-neutral 489, 781 in about 80 other languages, 7 named by their id. Names in non-Latin scripts (about 0.5% of nodes) give weak vectors with an English BERT |
| Pooling layer checks | five checks pass (no node gives zero, weights sum to 1, same result alone or in a batch, node order irrelevant, gradients reach all weights); nodes per article: PolitiFact median 71, max 1,127; GossipCop median 52, max 2,763 |
| Training loop test on made-up data | learns at learning rate 1e-3; with shuffled labels the validation loss never goes below 0.787 |
| Full-model runs, ablations, pruned graph, full fine-tuning, few-shot, word counts, new articles | section 2 |

## **4\. What the paper says (checked against the paper)**

**Confirmed in the paper**

* Table 1: PolitiFact 442 real, 371 fake (813), 1,449 words and 55 entities per article on average; GossipCop 9,714 real, 4,415 fake (14,129), 576 words and 29 entities.  
* Full-scale and few-shot protocol: 10% validation \+ 5-fold cross-validation; k \= 2, 4, 8, 16, 100 with a validation set of the same size, 10 random seeds, average after deleting the maximum and the minimum.  
* Settings: BERT-base with adapters (BERT frozen), TagMe, GAT for the coarse branch, 2 attention heads in the pooling layer, hidden size 200 and dropout 0.2 in the classifier, Adam, learning rate 1e-5, batch size 10, fake news is the positive class.  
* Graphs: the interaction node is connected to every entity; each entity is connected to its first-order neighbours; G′ removes the neighbours of degree one.  
* Equations: Eq. 1 adapter, Eq. 2 coarse vector a, Eqs. 3–4 attentive pooling (query from the article, keys and values from the entities and remaining neighbours), Eqs. 5–6 classifier, Eq. 7 loss (cross-entropy summed over the training set \+ λ/2·‖Θ‖²).

**Results of the paper (F1 of the fake class, %)**

|  | PolitiFact | GossipCop |
| :---- | :---- | :---- |
| KAPALM, full-scale (Table 2\) | 91.34 | 71.68 |
| Without attentive pooling (Table 3\) | 90.05 | 70.99 |
| Without interaction node (Table 3\) | 89.72 | 71.02 |
| BERT frozen \+ graph (Table 4\) | 87.27 | 50.99 |
| Full fine-tuning \+ graph (Table 4\) | 90.05 | 71.53 |
| Pruned graph in both branches (Table 5\) | 90.88 | 71.48 |
| Best baseline, KPL (Table 2\) | 89.52 | 69.20 |
| KAPALM few-shot, k \= 2 / 4 / 8 / 16 / 100 (Table 2\) | 52.78 / 52.66 / 55.49 / 71.74 / 85.77 | 42.26 / 44.58 / 44.69 / 44.51 / 60.03 |
| KPL few-shot, k \= 2 / 4 / 8 / 16 / 100 (Table 2\) | 61.25 / 63.92 / 68.34 / 74.60 / 83.51 | 37.80 / 38.78 / 40.20 / 41.63 / 51.72 |

**What the paper does not say (so these are our choices):** which knowledge graph, the TagMe thresholds, how neighbours are fetched, number of graph-attention layers and heads and their sizes, adapter size and place, the maximum text length, number of epochs, the L2 coefficient, whether the folds are stratified, and whether node names are encoded with the adapter model (it only says "pre-trained language models").

**Places where the paper disagrees with itself**

* The text says removing the pooling layer drops F1 by 1.34 on PolitiFact; the tables give 91.34 − 90.05 \= 1.29.  
* The text says \+2.45 over KPL on GossipCop; the tables give 71.68 − 69.20 \= 2.48.  
* The text on Table 4 says KAPALM is "worse" than the frozen and fully fine-tuned variants, but the table shows KAPALM with adapters is the best of the three. We follow the tables.  
* The paper's Figure 1 shows plain lines between nodes (no arrows), so it neither confirms nor contradicts "outgoing links only".

  ## **5\. What we found that changes how to read the results**

* Fake share on PolitiFact: 41% in the listing, 55% after the crawl, 63% after cleaning; the paper has 46%. "Always fake" scores 0.77 here (about 0.63 at the paper's share), so our scores cannot be compared directly with the paper's.  
* GossipCop's fake class is 56% of the paper's size ("always fake" scores 0.34).  
* Real PolitiFact articles have about 3.1 times more entities than fake ones and are 2.4 times larger in G. The false-link rule did not explain this (ratio 3.19 → 3.12). On GossipCop the ratio is only 1.13 and size gives nothing over "always fake".  
* The classes differ in period: 194 of 207 dated fake PolitiFact articles are from 2016–2018, and 47 of 50 dated real ones are from 2016 or earlier. Frequent entities are skewed (Iraq War about 90% real, Donald Trump 86% fake).  
* Some websites are shortcuts: radaronline.com is about 89% fake in GossipCop; in PolitiFact yournewswire.com is 14 of 14 fake and abcnews.go.com 20 of 20 real.  
* Adapters and the graph branches give no gain larger than the spread between folds (0.03–0.04). The paper's ablation gaps (1.3 to 1.6 points) are smaller than that spread, so our data can neither confirm nor reject them.  
* Word counts alone reach 0.930, as high as our best neural models.  
* Some folds are much easier than others (folds 3 and 4 give about 0.87 and 0.98 in all adapter runs).  
* With learning rate 1e-4 the model overfits after 2–4 epochs; with 1e-5 (the paper's value) training is stable.  
* Predictions on new articles are unstable (the five models differ by 22–32 points) and are affected by cutting the text at 512 tokens.  
- &nbsp;