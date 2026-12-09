# ReadMe File Final Project Proposal and Checkin

# 1 Direction
### Topic: Subject Explorer for Library

**About**: Catalog search answers "find items about X." This system answers a different question for
people who do not know the right search term: **"what is X connected to, and how?"**

- **Input:** a topic word (e.g. "lighthouses") or a pair of topics.
- **Output:** (a) related topics ranked by how strongly they overlap with the query, each with
  the catalog items that justify the link; (b) a chain of topics linking two topics, each hop
  backed by and showing real items (c) kid-friendly search method tbd

### Data Source:

| | |
|---|---|
| Dataset | Free to Use and Reuse Data Package, LC Labs (with AVP) |
| Location | https://data.labs.loc.gov/free-to-use/ (file: `metadata.jsonl`) |
| Version | README v1.2 (2024-04-17); dataset page lists "date updated 2024-03-22" |
| Size | 2,610 records, one per digital object |
| Access | Direct download, no key. Data is a snapshot; live collection may have changed. |

### Data Structure/Algorithm I am using: DJS


### Target Grade: A

# 2 Progress:
Repository Link:
What runs?
data_v2.ipynb
- Jupyter Notebook that runs a preliminary version of the subject connector.
- sampling results in data_v2_ipynb_output in checkin_outputs folder.

command_line_v2
- Command line tool 
- sampling results as screenshots in checkin_outputs

kid-friendly.ipynb
- output in review folder




# 3 Confirmation
I have read the Final Deliverables document, and I understand what the final submission must contain.
Question - What advice do you have for me to bring this project to an A or A- level?