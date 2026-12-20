"""Flask backend: serves the page and exposes the check, apply and compare endpoints."""
from flask import Flask, jsonify, render_template, request

from checker import SpellChecker, apply_edits
from grammar import compare_orders

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 128 * 1024   # reject oversized requests with HTTP 413
checker = SpellChecker()          # loads the Brown Corpus model once at start-up


@app.get("/")
def index():
    return render_template("index.html")


def read_input():
    """Validate the JSON body shared by all POST endpoints. Raises ValueError on bad input."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValueError("Send a JSON object.")
    text = payload.get("text")
    glossary = payload.get("glossary", "")
    if not isinstance(text, str) or not text.strip() or len(text) > 5000:
        raise ValueError("Enter between 1 and 5,000 characters of text.")
    if not isinstance(glossary, str) or len(glossary) > 500:
        raise ValueError("Keep the glossary within 500 characters.")
    return text, glossary, payload


@app.errorhandler(ValueError)
def invalid_input(error):
    """Turn validation errors into HTTP 400 with a message the page can display."""
    return jsonify(error=str(error)), 400


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify(error="The request is too large."), 413


@app.post("/api/check")
def check():
    """Return every suspect word with ranked alternatives, scores and reasons."""
    text, glossary, _ = read_input()
    return jsonify(issues=checker.analyze(text, glossary=glossary))


@app.post("/api/apply")
def apply():
    """Apply the user's chosen replacements and print original and corrected text to the terminal."""
    text, glossary, payload = read_input()
    selections = payload.get("selections")
    if not isinstance(selections, dict):
        raise ValueError("Choose a valid replacement for each selected issue.")
    # Re-run the analysis on the server so the client can only choose from genuine alternatives.
    issues = {str(issue["start"]): issue for issue in checker.analyze(text, glossary=glossary)}
    edits = []
    for offset, replacement in selections.items():
        issue = issues.get(offset)
        if not issue or replacement not in [option["text"] for option in issue["alternatives"]]:
            raise ValueError("A choice no longer matches the text. Check the text again.")
        edits.append({"start": issue["start"], "end": issue["end"], "replacement": replacement})
    corrected = apply_edits(text, sorted(edits, key=lambda edit: edit["start"]))
    print(f"Original  {text!r}\nCorrected {corrected!r}", flush=True)
    return jsonify(original=text, corrected=corrected)

@app.post("/api/compare")
def compare():
    """Run spelling-then-grammar and grammar-then-spelling and return both outputs."""
    text, _, _ = read_input()
    outcomes = compare_orders(text, checker)
    return jsonify(strategies={
        name: {"intermediate": middle, "final": final} for name, (middle, final) in outcomes.items()})
