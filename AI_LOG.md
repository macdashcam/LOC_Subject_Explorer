# AI log

Platform: Claude AI

2026-11-30 (session 1): first exploration scripts and debugging

Asked: For scripts to measure subject co-occurrence, connectivity, and path quality.

Errors fixed: The first script assumed one JSON object per line and failed on the sample .json file ('list' object has no attribute 'get'). I fixed it after checking the file structure. A later OSError came from running a sys.argv-based script in a Jupyter notebook; I set the path directly.

Kept: Connected-components check, BFS vs. Dijkstra comparison, Jaccard-based edge weights.

2026-11-30 (session 1): evaluating results and rejecting a hypothesis

Claude's claim that the data disproved: Claude guessed the graph was held together by generic hub terms like "united states." I ran a hub-removal experiment. Connectivity barely changed (largest component ~97% even after removing 44 hubs), so the claim was wrong, and I did not use it in SPEC.md.

My own observation: Paths were connecting topics through format and genre terms (color, photographic prints), which are irrelevant to a user. [Confirm this was your observation, as it appeared in the conversation.] That led to the format stoplist.

Kept from Claude: Building the stoplist from the dataset's own format fields (principled, documentable) instead of a hand-made list; a hub penalty (LAM) in the edge cost.
Rejected: Claude's suggestion to use a narrower stoplist (dropping Genre). Results showed it leaked format terms (lantern slides, chromolithographs, photochrom prints), so I kept the wider one.

2026-11-30 (session 1): data contract v1 and explore_v2.py

Asked: For a second version of the script with -- splitting of headings, the wide stoplist, topic lookup by word, a hub-pruned BFS baseline, and clearer path examples.

Kept: All of the above, packaged as a SubjectGraph class.
Found by running it and patched: Junk node values (-, n-us) appearing in results, duplicated person names with and without life dates, and lantern slides missing from the stoplist.
Left unfixed (documented as limitations): Near-duplicate topics such as united states / america and new york / new york (state).

2026-11-30 (session 1): SPEC.md draft

Asked: For a draft of the data contract, DS&A decision, falsification line, and limitations using my measured numbers.

Kept: The structure and the honest framing that neighbors mode doesn't need a graph while path mode does. Changed / still to verify: [what you edited]. Numbers marked "v2 run" must be refreshed after rerunning the patched script. The d^L path-count figure is an estimate Claude made from average degree.

Open decision, not yet resolved: Hub-pruned BFS reached 0% hub routing (3.52 hops, 98% reachable) while Dijkstra at LAM=1.0 still routed 37% of paths through hubs (3.21 hops). I will test both on hand-picked related pairs before claiming Dijkstra is better.