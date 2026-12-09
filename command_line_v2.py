# command line version 2 

"""Subject Explorer (command line) for the LoC "Free to Use and Reuse" metadata.

Usage:
  python subject_explorer.py                          interactive prompt (default data path)
  python subject_explorer.py DATA.jsonl               interactive prompt, explicit data file
  python subject_explorer.py -q "lighthouse"          one-shot: related topics + items, then exit
  python subject_explorer.py -p bridges immigrants    one-shot: path between two topics
  python subject_explorer.py -q horses --top 5 --items 3
  python subject_explorer.py -h                       all options

Matching is lemmatized, so lighthouse / lighthouses and slave / slaves are one topic.
Interactive commands:  topic words | a -> b | :more | :help | :quit
"""
import argparse
import collections
import heapq
import itertools
import json
import math
import re
import sys
from pathlib import Path

# Default data file: data/metadata.jsonl next to this script (override with the DATA argument).
DEFAULT_PATH = Path(__file__).resolve().parent / "data" / "metadata.jsonl"

HUB = 100            # nodes on more than this many items are hubs
LAM = 1.0            # hub-penalty strength used for path queries
MIN_SHARED = 2       # neighbor must share at least this many items
MAX_MATCHED = 8      # find_topics keeps the 8 most frequent matching headings (SPEC limitation)
PAGE = 8             # items shown per page

HAND_STOP = {"color", "hand-colored", "lantern slides"}
ALLOW = {"ethnography"}


# ------------------------------------------------------------- lemmatizing
def _make_lemmatizer():
    """WordNet noun lemmatizer; falls back to a crude plural stripper if NLTK/WordNet is missing."""
    try:
        from nltk.stem import WordNetLemmatizer
        lem = WordNetLemmatizer()
        try:
            lem.lemmatize("tests")
        except LookupError:
            import nltk
            nltk.download("wordnet", quiet=True)
            lem.lemmatize("tests")
        return lambda w: lem.lemmatize(w, pos="n")
    except Exception:
        print("(NLTK/WordNet unavailable: using simple plural stripping. "
              "pip install nltk to improve matching.)")

        def crude(w):
            if len(w) > 4 and w.endswith("ies"):
                return w[:-3] + "y"
            if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
                return w[:-1]
            return w
        return crude


_lemma = _make_lemmatizer()
_ALPHA = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")


def canon(text):
    """Lemmatized form of a phrase, used only as an internal key.
    'lighthouses' -> 'lighthouse'; 'united states' -> 'united state' (display name stays 'united states')."""
    return _ALPHA.sub(lambda m: _lemma(m.group(0)), text.lower())


# ------------------------------------------------------------------ parsing
def as_list(v):
    if not v:
        return []
    return [v] if isinstance(v, str) else list(v)


DATE_SEG = re.compile(r"^\d{4}(?:-\d{4})?$")
LIFE_DATES = re.compile(r",\s*[\d\-?c.\s]+$")
AREA_CODE = re.compile(r"[a-z]{1,2}-[a-z]{2}")


def segments(raw):
    """Split one heading into normalized segments (SPEC section 2.3 rules 1-5)."""
    parts = re.split(r"\s*--\s*", raw.strip().lower())
    segs = []
    for p in parts:
        p = p.strip(" ,")
        if p.count(",") >= 2 and LIFE_DATES.search(p):      # 'holiday, billie, 1915-1959'
            p = LIFE_DATES.sub("", p).strip(" ,")
        if not p or DATE_SEG.match(p):
            continue
        if not re.search(r"[^\W\d_]", p) or AREA_CODE.fullmatch(p):   # '-', 'n-us'
            continue
        segs.append(p)
    if len(segs) > 1 and segs[0] == "united states":
        segs = segs[1:]
    return segs


def build_stoplist(records):
    stop = set()
    for r in records:
        for fld in ("Medium", "Original_format", "Type_of_resource", "Genre"):
            for v in as_list(r.get(fld)):
                segs = segments(v)
                if segs:
                    stop.add(canon(segs[0]))
    return (stop | {canon(t) for t in HAND_STOP}) - {canon(t) for t in ALLOW}


# -------------------------------------------------------------------- graph
class SubjectGraph:
    """Co-occurrence graph of lemmatized subject nodes.

    Invariants:
      - every node key is canon(segment) and is not in the stoplist
      - freq[n] == len(items_by_node[n])
      - (a, b) in co implies a < b; co[(a, b)] = number of items carrying both
      - all edge costs >= 0 (required by Dijkstra)
      - display[n] is the most common original spelling of node n
    """

    def __init__(self, records, stop):
        self.records = records
        surface = collections.defaultdict(collections.Counter)
        self.item_nodes = []
        for r in records:
            ns = set()
            for fld in ("Subject_headings", "Subjects"):
                for raw in as_list(r.get(fld)):
                    for seg in segments(raw):
                        key = canon(seg)
                        if key in stop:
                            continue
                        ns.add(key)
                        surface[key][seg] += 1
            self.item_nodes.append(sorted(ns))
        self.display = {k: c.most_common(1)[0][0] for k, c in surface.items()}
        self.items_by_node = collections.defaultdict(set)
        for i, ns in enumerate(self.item_nodes):
            for n in ns:
                self.items_by_node[n].add(i)
        self.freq = {n: len(s) for n, s in self.items_by_node.items()}
        self.co = collections.Counter()
        for ns in self.item_nodes:
            for a, b in itertools.combinations(ns, 2):
                self.co[(a, b)] += 1
        self._adj = {}

    def adjacency(self, lam):
        """node -> [(neighbor, cost)], cost = (1 - Jaccard) + lam * ln(freq of node entered)."""
        if lam not in self._adj:
            adj = collections.defaultdict(list)
            f = self.freq
            for (a, b), c in self.co.items():
                w = 1 - c / (f[a] + f[b] - c)
                adj[a].append((b, w + lam * math.log(f[b])))
                adj[b].append((a, w + lam * math.log(f[a])))
            self._adj[lam] = adj
        return self._adj[lam]

    def dijkstra(self, s, t, lam=LAM):
        adj = self.adjacency(lam)
        dist, prev, done, pq = {s: 0.0}, {s: None}, set(), [(0.0, s)]
        while pq:
            d, u = heapq.heappop(pq)
            if u in done:
                continue
            done.add(u)
            if u == t:
                break
            for v, w in adj[u]:
                if d + w < dist.get(v, float("inf")):
                    dist[v] = d + w
                    prev[v] = u
                    heapq.heappush(pq, (d + w, v))
        if t not in prev:
            return None
        path = []
        while t is not None:
            path.append(t)
            t = prev[t]
        return path[::-1]

    def find_topics(self, phrase, limit=MAX_MATCHED):
        """Nodes containing the lemmatized phrase as whole words, most frequent first."""
        q = canon(phrase).strip()
        if not q:
            return []
        pat = re.compile(r"(?<![\w])" + re.escape(q) + r"(?![\w])")
        hits = [n for n in self.freq if pat.search(n)]
        if not hits and len(q) >= 6 and " " not in q:
            # Fallback for derived forms WordNet can't merge (slavery ~ slave):
            # match any node containing a word that starts with the first 5 letters.
            pre = re.compile(r"(?<![\w])" + re.escape(q[:5]))
            hits = [n for n in self.freq if pre.search(n)]
        return sorted(hits, key=lambda n: -self.freq[n])[:limit]

    def neighbors(self, matched, k=8, min_shared=MIN_SHARED):
        """(items, rows) where rows = [(node, shared_count, jaccard)] ranked by Jaccard."""
        items = set().union(*(self.items_by_node[n] for n in matched))
        counts = collections.Counter()
        for i in items:
            counts.update(self.item_nodes[i])
        rows = [(n, c, c / (len(items) + self.freq[n] - c))
                for n, c in counts.items() if n not in matched and c >= min_shared]
        rows.sort(key=lambda r: (-r[2], -r[1]))
        return items, rows[:k]

    def describe(self, i):
        r = self.records[i]
        title = str(r.get("Title"))[:90]
        url = r.get("Url") or ""
        return f"{title}  {url}".rstrip()


# ---------------------------------------------------------------------- CLI
def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def show_more(g, state):
    items, off, page = state.get("items", []), state.get("offset", 0), state.get("page", PAGE)
    if not items:
        print("  (nothing to page through yet)")
        return
    for i in items[off:off + page]:
        print(f"  - {g.describe(i)}")
    state["offset"] = off + page
    left = len(items) - state["offset"]
    if left > 0:
        print(f"  ... {left} more" + (" (type :more)" if state.get("interactive") else ""))


def show_topic(g, phrase, state, top=8):
    matched = g.find_topics(phrase)
    if not matched:
        print(f"  no topic matches {phrase!r}. Try a shorter or different word.")
        return
    shown = ", ".join(f"{g.display[n]} ({g.freq[n]})" for n in matched)
    items, rows = g.neighbors(matched, k=top)
    print(f"\nMatched {len(matched)} heading(s), {len(items)} item(s): {shown}")
    state["items"], state["offset"] = sorted(items), 0
    print(f"\nItems about '{phrase}':")
    show_more(g, state)
    if not rows:
        print(f"\nRelated topics: none share >= {MIN_SHARED} items with this topic.")
        return
    print("\nRelated topics (ranked by overlap; items that link them):")
    for n, c, j in rows:
        print(f"  * {g.display[n]}  (shared items={c}, overlap={j:.2f})")
        for i in sorted(items & g.items_by_node[n])[:2]:
            print(f"      - {g.describe(i)}")


def show_path(g, a_text, b_text, lam=LAM):
    ma, mb = g.find_topics(a_text, 1), g.find_topics(b_text, 1)
    if not ma or not mb:
        print("  could not match both topics.")
        return
    a, b = ma[0], mb[0]
    path = g.dijkstra(a, b, lam)
    if not path:
        print(f"  no connection between {g.display[a]!r} and {g.display[b]!r}.")
        return
    print("\n  " + " -> ".join(g.display[n] for n in path))
    for x, y in zip(path, path[1:]):
        i = sorted(g.items_by_node[x] & g.items_by_node[y])[:2]
        print(f"   {g.display[x]} + {g.display[y]}: " + " | ".join(g.describe(k) for k in i))


def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description="Explore topic relationships in the LoC Free to Use and Reuse metadata.")
    ap.add_argument("data", nargs="?", type=Path, default=DEFAULT_PATH,
                    help="path to metadata.jsonl (default: data/metadata.jsonl beside this script)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("-q", "--query", metavar="TOPIC",
                      help="one-shot: show related topics and items for TOPIC, then exit")
    mode.add_argument("-p", "--path", nargs=2, metavar=("A", "B"),
                      help="one-shot: show a chain of topics linking A to B, then exit")
    ap.add_argument("--top", type=int, default=8, help="related topics to show (default 8)")
    ap.add_argument("--items", type=int, default=PAGE, help="items listed per page (default %d)" % PAGE)
    ap.add_argument("--lam", type=float, default=LAM,
                    help="hub-penalty strength for path mode (default %.1f; 0 = shortest hop path)" % LAM)
    args = ap.parse_args(argv)
    if args.top < 1 or args.items < 1 or args.lam < 0:
        ap.error("--top and --items must be >= 1 and --lam must be >= 0")
    return args


def main(argv=None):
    args = parse_args(argv)
    if not args.data.exists():
        sys.exit(f"Data file not found: {args.data}\n"
                 "Pass the path to metadata.jsonl as the first argument.")
    records = load(args.data)
    g = SubjectGraph(records, build_stoplist(records))
    state = {"page": args.items}

    if args.query:
        show_topic(g, args.query, state, args.top)
        return
    if args.path:
        show_path(g, *args.path, lam=args.lam)
        return

    state["interactive"] = True
    print(f"Loaded {len(records)} items, {len(g.freq)} topics, {len(g.co)} links.")
    print("Type a topic (or 'a -> b' for a path). :help for commands, :quit to exit.")
    while True:
        try:
            q = input("\ntopic> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q in (":q", ":quit", "quit", "exit"):
            break
        if q == ":help":
            print(__doc__)
        elif q == ":more":
            show_more(g, state)
        elif "->" in q:
            a, b = (x.strip() for x in q.split("->", 1))
            show_path(g, a, b, args.lam)
        else:
            show_topic(g, q, state, args.top)


if __name__ == "__main__":
    main()