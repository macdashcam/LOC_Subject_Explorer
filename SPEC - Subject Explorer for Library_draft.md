# SPEC.md — Subject Explorer for Library of Congress "Free to Use and Reuse"

> **DRAFT v0.1.** Items marked **[TODO]** are not yet measured or built. Numbers marked
> *(v2 run)* come from `explore_v2.py` before its junk-value and name-date patches and must
> be refreshed after rerunning. Nothing in this file should be claimed in the defense unless it
> is either measured or marked as a known limitation.

## 1. What the system claims to do

Catalog search answers "find items about X." This system answers a different question for
people who do not know the right search term: **"what is X connected to, and how?"**

- **Input:** a topic word (e.g. "lighthouses") or a pair of topics.
- **Output:** (a) related topics ranked by how strongly they overlap with the query, each with
  the catalog items that justify the link; (b) a chain of topics linking two topics, each hop
  backed by real items; (c) **[TODO]** a third mode (topic/item detail view or bridge-subject
  list; the course requires at least three).
- **Scope:** one curated collection (2,610 items). It is a discovery prototype, not a
  replacement for the Library's search systems, and its results describe *this sample*, not
  the Library's holdings as a whole.

## 2. Data contract

### 2.1 Source

| | |
|---|---|
| Dataset | Free to Use and Reuse Data Package, LC Labs (with AVP) |
| Location | https://data.labs.loc.gov/free-to-use/ (file: `metadata.jsonl`) |
| Version | README v1.2 (2024-04-17); dataset page lists "date updated 2024-03-22" |
| Size | 2,610 records, one per digital object |
| Access | Direct download, no key. Data is a snapshot; live collection may have changed. |

### 2.2 Fields used

| Field | Populated (README) | Use |
|---|---|---|
| `Subject_headings` (LCSH, list) | 90.33% | node source |
| `Subjects` (keywords, list) | 97.06% | node source |
| `Medium`, `Original_format`, `Type_of_resource`, `Genre` | 95.16%, 100%, 92.71%, 69.53% | **only** to build the format stoplist |
| `Title` | 100% | display |
| `Id`, `Url` | 100% | **[TODO]** link back to loc.gov |

### 2.3 Cleaning and transformation (rules are implemented in `segments()` and `build_stoplist()`)

1. **Split.** Each heading is lowercased and split on `--` (with or without surrounding
   spaces). Every segment becomes its own node.
2. **Dates.** Pure-date segments (`1837-1908`) are dropped. Life dates after a person's name
   (`holiday, billie, 1915-1959`, i.e. two or more commas) are removed. Dates that are part of
   a topic name with a single comma (`world war, 1914-1918`) are kept, because they distinguish
   topics.
3. **Punctuation.** Leading/trailing spaces and commas are stripped. A trailing period is
   kept (`united states.` is a government-body heading, not the country).
4. **Generic root.** A leading `united states` is dropped when subdivisions follow
   (`united states--maine--portland` → `maine`, `portland`). `united states` alone is kept.
5. **Junk values.** Segments with no letters (`-`) and two-letter area codes (`n-us`) are dropped.
6. **Format stoplist.** The first segment of every value found in `Medium`,
   `Original_format`, `Type_of_resource` or `Genre` is treated as a description of the
   physical object, not a topic, and excluded. Hand additions: `color`, `hand-colored`,
   `lantern slides`. Allowlist (rescued as real topics): `ethnography` **[TODO: finalize after
   review]**. Size: 1,186 terms *(v2 run)*.
7. **Edges.** Nodes a and b are connected iff at least one item carries both. `co[(a,b)]` is
   the count of such items.

### 2.4 Assumptions

- Subject fields are controlled enough that equal strings mean equal topics. **This is only
  approximately true** (see limitations).
- A format term appearing in a format field is not a topic. This has known false positives.
- Co-occurrence on a record means topical relatedness. Curators of themed sets may also
  group items for reasons unrelated to subject.

### 2.5 Measured shape of the data *(v2 run)*

4,539 nodes; 32,980 edges; giant component 4,331 nodes (95%); 3,148 nodes (69%) appear on only
one item; 245 items (9.4%) have no usable node (empty subjects or only stoplisted terms). Hubs
(>100 items): `united states` (1,082), `america`, `american`, `washington (d.c.)`,
`new york (state)`, `women`, `new york`, `world war`, `history`. Graph build time: 0.20 s.

## 3. Data structure and algorithm decision

**Chosen:** an undirected weighted graph stored as adjacency lists in a dict
(`SubjectGraph`), with **Dijkstra's algorithm** for paths over the edge cost

`cost(a→b) = (1 − Jaccard(a, b)) + LAM · ln(freq(b))`

where Jaccard is the item-set overlap and `LAM` is a hub-penalty strength. All costs are ≥ 0,
which Dijkstra requires. The `ln(freq)` term makes entering a very common subject expensive.

**Alternatives considered**

| | Approach | Cost |
|---|---|---|
| A | Flat dict subject → co-occurring subjects with counts | neighbors O(degree); **cannot answer multi-hop queries** |
| B | BFS on the same graph (fewest hops) | O(V+E) |
| C | BFS with hub nodes removed as interior nodes | O(V+E) |
| D | Enumerate all paths up to length L, sort by cost | O(dᴸ); average degree d ≈ 14.5 here (2E/V), so roughly 4×10⁴ paths per pair at L=4, more because of hubs (estimate) |
| Chosen | Dijkstra with hub-penalized cost | O((V+E) log V) |

Build cost of the graph itself is O(Σ kᵢ²) over items with kᵢ nodes each, since every pair
of nodes on one item gets an edge. Neighbor queries cost O(Σ kᵢ) over the items matching the
query.

**Where the graph matters, and where it does not (stated honestly)**

- *Neighbors mode does not need a graph.* It is a one-hop question, and alternative A answers
  it equally well. What matters there is the ranking: raw counts put `united states` first for
  almost every query, while Jaccard overlap surfaces specific topics (e.g. `horses` → raw top
  results `united states`, `america`; Jaccard top results `montana`, `merry-go-rounds`).
- *Path mode does need graph traversal.* Two subjects that never share an item can only be
  linked through intermediate subjects.

**Measured comparison** (300 random pairs from the giant component, seed 0; *v2 run*):

| Method | Avg hops | Paths with a hub as interior node |
|---|---|---|
| BFS, hubs allowed | 2.73 | 80% |
| BFS, hubs pruned | 3.52 (98% of pairs reachable) | 0% by construction |
| Dijkstra, LAM = 0 | 2.73 | 73% |
| Dijkstra, LAM = 0.25 / 0.5 / 1.0 | 2.82 / 3.01 / 3.21 | 60% / 48% / 37% |

At LAM = 0 versus 1.0, 110 of 300 pairs route through a hub at LAM = 0 but not at LAM = 1.0.

**What this does and does not show.** The hub penalty reduces hub routing smoothly, and
Dijkstra at LAM = 1.0 finds shorter paths (3.21 hops) than hub-pruned BFS (3.52). But
hub-pruned BFS eliminates hub routing entirely and is simpler. **Whether Dijkstra's soft
penalty is better than hard pruning is not yet established.** Two possible advantages remain
to be tested: it never fails to find a path (pruned BFS fails on 2% of pairs), and it uses
edge strength, so it prefers tightly linked hops over loosely linked ones, which pruned BFS
treats as equal. **[TODO]** Test with 15–20 hand-chosen related pairs judged by a person, and
report which method returns the more sensible chain. Random pairs are a weak quality measure
because most are unrelated, and the paths returned for them at high LAM wander through generic
mid-frequency topics (e.g. `commemoration → domestic life → estates`).

**Choice of LAM.** **[TODO]** Pick from the sweep above plus the human-judged test, and
record the reason.

**Scaling.** **[TODO]** Time graph build, neighbors, and Dijkstra at 1k, 2.6k, and ~20k records
(second collection pulled via the loc.gov API), and compare with alternative D on pairs where it
is feasible.

## 4. Falsification line

**If `SubjectGraph.dijkstra()` returns, for any pair of nodes in a graph small enough to
enumerate every path, a path whose total cost is higher than the cheapest path found by
exhaustive search, or if any returned edge (a, b) is not backed by at least one catalog item
carrying both a and b, the path contract is broken.**

Additional checkable conditions:

- No stoplisted term appears in any node, path, or neighbor list.
- Every neighbor result has at least 2 shared items, and its shared-item count equals the size
  of the actual intersection of the two item sets.
- The query's own matched headings never appear in its neighbor list.

## 5. Guarantees and non-guarantees

**Guaranteed (and tested, once the tests exist):** every edge corresponds to real items;
Dijkstra returns the minimum-cost path under the stated cost; stoplisted terms never appear;
the parsing rules in §2.3 behave as written on the listed examples.

**Not guaranteed:**

- **Semantic quality of paths.** Cost minimization does not make a path meaningful. Paths
  between unrelated topics are arbitrary.
- **Coverage.** Only 31% of nodes (1,391 of 4,539) appear on two or more items, so most
  subjects have no neighbors at the minimum-overlap threshold. Sparse topics return nothing
  (`baseball` returned no neighbors in the v2 run).
- **Duplicate topics.** `united states`, `america`, `american`; `new york` and `new york (state)`;
  `world war` and `world war, 1939-1945` remain separate nodes. Their edges are split between
  them.
- **Stoplist accuracy.** Some format-like terms are also topics (`maps`, `group portraits`,
  `aerial views`, `advertisements`, `correspondence`), and some format terms are not in the
  metadata fields (`lantern slides` had to be added by hand). Rule of thumb: false negatives
  leak format words into results; false positives remove real topics.
- **Representativeness.** The collection is curated for variety, so results (for example,
  `bridges` neighbors skew toward Japanese prints) reflect curation, not the Library's
  holdings.
- **Terminology.** Per the data README, historical descriptions may include outdated or
  offensive terms. They are shown as catalogued.
- **Freshness.** Snapshot from 2023–2024.

## 6. Tests that back each claim **[TODO: write]**

| Claim | Test |
|---|---|
| Parsing rules | `Cleveland, Grover,--1837-1908` → `cleveland, grover`; `United States--Maine--Portland` → `maine`, `portland`; `world war, 1914-1918` unchanged; `-` and `n-us` dropped; `x-ray` kept |
| Edge invariant | for every edge, ≥1 item contains both nodes; `co` equals the count |
| Dijkstra optimality | on many small random graphs, cost equals brute-force minimum |
| **Discriminating test** | hand-built graph where BFS routes through a hub and Dijkstra at LAM > 0 takes a longer non-hub route; a broken Dijkstra that ignores `LAM` fails it |
| Stoplist | no stoplisted term in any node |
| Neighbors | min-shared threshold, matched headings excluded, Jaccard ranking correct on a toy example |
| Broken-implementation checks | a "shortest path" that returns any path, or a neighbor ranking by raw count, must fail a test |

## 7. Interface **[TODO]**

Streamlit app with: (1) related-topics search, (2) path between two topics with the items
behind each hop, (3) **[TODO]** third mode.