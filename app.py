"""Flask back end for the intelligent spell checker.

Routes:
    GET  /             Serves the single-page interface (templates/index.html).
    POST /api/check    Returns the detected issues, ranked alternatives and an
                       explanation for each one.
    POST /api/apply    Applies the user's accepted or chosen corrections, returns
                       the original and corrected text and prints both to the
                       terminal.
    POST /api/compare  Runs the Task B experiment on the input: spelling then
                       grammar, and grammar then spelling, with intermediate and
                       final outputs.

All routes take a JSON body ``{"text": ..., "glossary": ...}``. The model is
loaded once at start-up so each request only does candidate lookup and scoring.
"""
from flask import Flask, jsonify, render_template, request

from checker import SpellChecker, apply_edits
from grammar import compare_orders

app = Flask(__name__)
# Reject oversized bodies before parsing them (128 KB is far above the 5,000
# character text limit enforced in read_input).
app.config["MAX_CONTENT_LENGTH"] = 128 * 1024
# Loading data/model.json takes a moment, so one shared checker serves all requests.
checker = SpellChecker()


@app.get("/")
def index():
    """Serve the web interface."""
    return render_template("index.html")


def read_input():
    """Validate the JSON body and return (text, glossary, full payload).

    Raises ValueError, which the error handler below turns into a 400 response
    with a readable message for the interface.
    """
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
    """Return validation problems as JSON so the page can show them."""
    return jsonify(error=str(error)), 400


@app.errorhandler(413)
def payload_too_large(_error):
    """Return a JSON message when the body exceeds MAX_CONTENT_LENGTH."""
    return jsonify(error="The request is too large."), 413


@app.post("/api/check")
def check():
    """Detect spelling and real-word errors and return ranked suggestions.

    Each issue has character offsets, the original word, up to five scored
    alternatives, the preselected recommendation (None means "Keep original")
    and a reason that states the score, margin, corpus count and context evidence.
    """
    text, glossary, _ = read_input()
    return jsonify(issues=checker.analyze(text, glossary=glossary))


@app.post("/api/apply")
def apply():
    """Apply the corrections the user accepted or picked.

    ``selections`` maps an issue's start offset to the chosen replacement.
    Issues the user rejected ("Keep original") are simply left out. The text is
    re-analysed on the server so a client cannot inject an arbitrary edit: every
    replacement must be one of the alternatives the checker offered.
    """
    text, glossary, payload = read_input()
    selections = payload.get("selections")
    if not isinstance(selections, dict):
        raise ValueError("Choose a valid replacement for each selected issue.")
    issues = {str(issue["start"]): issue for issue in checker.analyze(text, glossary=glossary)}
    edits = []
    for offset, replacement in selections.items():
        issue = issues.get(offset)
        if not issue or replacement not in [option["text"] for option in issue["alternatives"]]:
            raise ValueError("A choice no longer matches the text. Check the text again.")
        edits.append({"start": issue["start"], "end": issue["end"], "replacement": replacement})
    corrected = apply_edits(text, sorted(edits, key=lambda edit: edit["start"]))
    # Assignment requirement: show the original and corrected text in the terminal too.
    print(f"Original  {text!r}\nCorrected {corrected!r}", flush=True)
    return jsonify(original=text, corrected=corrected)


@app.post("/api/compare")
def compare():
    """Run both correction orders and return intermediate and final sentences."""
    text, _, _ = read_input()
    outcomes = compare_orders(text, checker)
    return jsonify(strategies={
        name: {"intermediate": middle, "final": final} for name, (middle, final) in outcomes.items()})
