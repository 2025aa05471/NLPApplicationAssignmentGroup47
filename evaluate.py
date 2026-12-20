"""Run both assignment experiments and write the exact observations as JSON."""
import argparse
import json
from collections import Counter
from pathlib import Path

from checker import SpellChecker, token_matches
from grammar import compare_orders

DIRECTORY = Path(__file__).parent / "evaluation"


def fraction(numerator, denominator):
    """Ratio rounded to four places, or None when the denominator is zero."""
    return round(numerator / denominator, 4) if denominator else None


class Metrics:
    """Accumulates token- and sentence-level counts across cases.

    Detection (TP/FP/FN) compares flagged tokens with labelled error tokens.
    A flagged error counts as detected even if the checker abstains.
    Correction accuracy = labelled tokens replaced by an acceptable word / all
    labelled tokens. False correction rate = unlabelled tokens changed / all
    unlabelled tokens. Sentence correctness = output equals any acceptable sentence.
    """

    def __init__(self):
        self.counts = Counter({key: 0 for key in (
            "true_positives", "false_positives", "false_negatives", "gold_errors",
            "corrected_errors", "clean_tokens", "clean_tokens_changed",
            "correct_sentences", "sentences",
        )})

    def record(self, row, output, findings=None):
        """Score one case. ``findings`` (flagged issues) enables detection metrics."""
        original = list(token_matches(row["original"]))
        corrected = list(token_matches(output))
        if len(original) != len(corrected):
            raise ValueError(f"{row['id']} violates the experiment's single-token edit contract.")
        gold = {edit["token_index"]: set(edit["acceptable"]) for edit in row["edits"]}
        changes = {index: after.group() for index, (before, after)
                   in enumerate(zip(original, corrected)) if before.group() != after.group()}
        clean_changes = changes.keys() - gold.keys()
        self.counts.update({
            "gold_errors": len(gold),
            "corrected_errors": sum(changes.get(index) in options for index, options in gold.items()),
            "clean_tokens": len(original) - len(gold),
            "clean_tokens_changed": len(clean_changes),
            "correct_sentences": int(output in row["acceptable_sentences"]),
            "sentences": 1,
        })
        if findings is not None:
            indices = {(token.start(), token.end()): index for index, token in enumerate(original)}
            predicted = {indices[issue["start"], issue["end"]] for issue in findings}
            self.counts.update({
                "true_positives": len(predicted & gold.keys()),
                "false_positives": len(predicted - gold.keys()),
                "false_negatives": len(gold.keys() - predicted),
            })

    def summary(self, detection=False):
        """Return the counts plus the derived rates (and P/R/F1 if ``detection``)."""
        counts = self.counts
        result = {**counts, "correction_accuracy": fraction(counts["corrected_errors"], counts["gold_errors"]),
                  "false_correction_rate": fraction(counts["clean_tokens_changed"], counts["clean_tokens"]),
                  "sentence_correctness": fraction(counts["correct_sentences"], counts["sentences"])}
        tp, fp, fn = (counts[key] for key in ("true_positives", "false_positives", "false_negatives"))
        if detection:
            result.update({"precision": fraction(tp, tp + fp), "recall": fraction(tp, tp + fn),
                           "f1": fraction(2 * tp, 2 * tp + fp + fn)})
        else:
            for key in ("true_positives", "false_positives", "false_negatives"):
                del result[key]
        return result


def run_spelling(checker, rows):
    """Task A: run the dictionary baseline and the contextual checker on every case."""
    methods = {"dictionary_baseline": True, "contextual": False}
    stats = {name: Metrics() for name in methods}
    details = []
    for row in rows:
        detail = dict(row, methods={})
        for name, baseline in methods.items():
            findings = checker.analyze(row["original"], baseline=baseline)
            corrected = checker.correct(row["original"], baseline=baseline)
            stats[name].record(row, corrected, findings)
            detail["methods"][name] = {"corrected": corrected, "findings": findings}
        details.append(detail)
    return {"metrics": {name: measure.summary(detection=True) for name, measure in stats.items()},
            "cases": details}


def run_grammar(checker, rows):
    """Task B: spelling only, spelling then grammar, grammar then spelling."""
    methods = ("spelling_only", "spell_then_grammar", "grammar_then_spell")
    stats = {name: Metrics() for name in methods}
    details = []
    for row in rows:
        outcomes = compare_orders(row["original"], checker)
        outcomes["spelling_only"] = (row["original"], checker.correct(row["original"]))
        for name, (_, final) in outcomes.items():
            stats[name].record(row, final)
        details.append(dict(row, methods={name: {"intermediate": middle, "final": final}
                                          for name, (middle, final) in outcomes.items()}))
    return {"metrics": {name: measure.summary() for name, measure in stats.items()}, "cases": details}


def main():
    """Run both experiments, print the metrics and write evaluation/results.json."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DIRECTORY / "results.json")
    args = parser.parse_args()
    checker = SpellChecker()
    report = {}
    for name, run in (("spelling", run_spelling), ("grammar", run_grammar)):
        rows = json.loads((DIRECTORY / f"{name}_cases.json").read_text())
        report[name] = run(checker, rows)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({name: result["metrics"] for name, result in report.items()}, indent=2))


if __name__ == "__main__":
    main()
