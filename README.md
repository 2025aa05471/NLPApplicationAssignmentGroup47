# Intelligent Spell Checker

NLP Applications · Assignment 1 · Problem Statement 2 · Group 47

| Name | BITS ID |
|---|---|
| Wali Haider | 2025ab05295 |
| Agarwal Rankit Atulkumar | 2025ab05296 |
| Kavirayani Shankara Phanindra Sarma | 2025aa05471 |
| Maria Philomine Preethi L | 2025aa05900 |

Code repository: https://github.com/2025aa05471/NLPApplicationAssignmentGroup47

A Flask app that highlights English spelling and word-choice errors, ranks possible corrections, and lets the user accept, reject, or choose an alternative. A grammar component corrects subject–verb agreement, indefinite articles and plural agreement after quantifiers. The app and the batch experiment compare spelling-first and grammar-first correction.

![The browser app showing highlighted original text, ranked suggestions, and the corrected result](screenshots/lab-06-corrected-text.png)

## Run locally

Install Python 3.10 or later. From the folder containing `app.py`, run the commands for your operating system.

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app app run --host 127.0.0.1 --port 5183
```

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5183
```

Open [http://127.0.0.1:5183/](http://127.0.0.1:5183/) and choose **Load example** or enter your own text. Choose **Check text**, review the suggestions, and select **Apply selected changes**. Use **Keep original** to reject an edit. Click a highlighted word to jump to its suggestions. Choose **Compare correction orders** to see the intermediate and final output of both strategies. The app displays both versions in the browser and prints them to the Flask terminal. Add names or specialist terms to **Custom glossary** to preserve them.

The app uses a bundled model and runs offline after Flask is installed.

## Course virtual lab

Use the same setup commands from the project folder in the course lab. If the lab runs on another machine, use its browser preview or port forwarding for port 5183. If the lab preview requires listening on all interfaces, replace `--host 127.0.0.1` with `--host 0.0.0.0`.

The web app and batch evaluation were run in BITS Prayogshala. See the [lab screenshots](docs/technical-report.md#virtual-lab-evidence) and the [results](evaluation/results.json).

## Reproduce the results

From the same Python environment, run this command. On Windows use `.\.venv\Scripts\python.exe evaluate.py`.

```bash
python evaluate.py
```

The command prints aggregate metrics and regenerates [evaluation/results.json](evaluation/results.json), which contains each case, the suggested edits, and intermediate and final grammar outputs.

| Experiment | Cases | Result |
|---|---:|---|
| Spelling | 46 | The contextual checker corrected 30 of 35 labelled errors and reached 95.65% detection F1. The dictionary baseline corrected 23 of 35 and reached 81.97% detection F1. |
| Grammar order | 34 | Spelling first produced 26 fully correct sentences. Grammar first produced 22. |

These figures describe the included evaluation set, which contains cases used to refine the checker. The [technical report](docs/technical-report.md) includes the scoring method, test design, failure analysis, two external proofing-tool comparisons, and the proposed architecture diagram.

## Run the tests

```bash
python -m pytest
```

The tests cover candidate generation, the grammar rules, clean controls, the order comparison and the Flask endpoints.

## Repository contents

| Path | Contents |
|---|---|
| [app.py](app.py), [templates/](templates/), [static/](static/) | Flask server and web interface |
| [checker.py](checker.py), [grammar.py](grammar.py) | Spelling ranker and grammar rules |
| [data/](data/) | Bundled word and context counts, glossary, and curated language lists |
| [evaluation/](evaluation/) | Labelled datasets, recorded results, and external comparison output |
| [tests/](tests/), [pytest.ini](pytest.ini) | Unit and endpoint tests |
| [screenshots/](screenshots/) | Lab evidence: [tests and metrics](screenshots/lab-01-tests-and-spelling-metrics.png), [ranked suggestions](screenshots/lab-05-ranked-suggestions.png), [completed correction](screenshots/lab-06-corrected-text.png), [terminal output](screenshots/lab-07-terminal-output.png), [failure case](screenshots/lab-08-failure-review.png) and [order comparison](screenshots/lab-10-order-comparison-differs.png) |

The local scoring data uses the Brown Corpus. Its [redistribution notice](data/BROWN-README.txt) is included, and the [technical report](docs/technical-report.md#references) lists the external resources.
