# ReadMe File Final Project Proposal and Checkin

# 1 Direction
### Topic: Subject Explorer for Library

**About**: This catalog search tool aids search and findability by resolving the issue when people do not know the right search term and answers **"what is X connected to, and how?"** It creates a weighted graph that links topics from the LoC Free to Use and Reuse metadata collection (https://data.labs.loc.gov/free-to-use/) and offers related topic search, with Dijkstra's topic-to-topic paths with hub-penalized edge costs to avoid generic hubs like "united states" (BFS ran through a hub 80% of the time), and a kid-friendly mode. The target grade is an A.



| | |
|---|---|
| Dataset | Free to Use and Reuse Data Package, LC Labs (with AVP) |
| Location | https://data.labs.loc.gov/free-to-use/ (file: `metadata.jsonl`) |
| Version | README v1.2 (2024-04-17); dataset page lists "date updated 2024-03-22" |
| Size | 2,610 records, one per digital object |
| Access | Direct download, no key. Data is a snapshot; live collection may have changed. |


# 2 Progress:
Repository Link: https://github.com/macdashcam/LOC_Subject_Explorer

What runs?
data_v2.ipynb
- Jupyter Notebook that runs a preliminary version of the subject connector.
- sampling results in data_v2_ipynb_output in checkin_outputs folder in Github Repo.

command_line_v2
- Command line tool 
- sampling results as screenshots in checkin_outputs in GitHub Repo

kid-friendly.ipynb
- creates human-review files of topic keywords for kid-friendly mode. output is in the review folder in GitHub Repo


# 3 Confirmation
I have read the Final Deliverables document, and I understand what the final submission must contain.
