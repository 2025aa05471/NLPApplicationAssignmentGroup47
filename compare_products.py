"""Collect raw results for the same eight sentences from two local tools."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

DATA = Path(__file__).parent / "evaluation"
# Cases chosen to cover agreement, prepositions, interacting errors, ambiguity and a clean control.
SUBSET = ("G03", "G07", "G09", "G10", "G14", "G16", "G19", "G21")


def main():
    """Run the eight-sentence subset through Harper and the macOS proofreader and save raw output."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harper", required=True, type=Path, help="Path to the Harper CLI executable")
    parser.add_argument("--apple", required=True, type=Path, help="Path to the compiled Swift helper")
    args = parser.parse_args()
    rows = {row["id"]: row for row in json.loads((DATA / "grammar_cases.json").read_text())}
    subset = [rows[case] for case in SUBSET]
    apple = subprocess.run([args.apple.resolve()], input=json.dumps(subset),
                           text=True, capture_output=True, check=True, timeout=60)
    if "received error" in apple.stderr or "connection invalidated" in apple.stderr:
        raise RuntimeError("macOS proofreading service could not be reached.")
    apple_findings = {row["id"]: row["findings"] for row in json.loads(apple.stdout)}
    harper_version = subprocess.check_output([args.harper.resolve(), "--version"], text=True).strip()
    apple_version = subprocess.check_output(["sw_vers", "-productVersion"], text=True).strip()

    with TemporaryDirectory() as temporary:
        dictionary = Path(temporary) / "words.txt"
        dictionary.touch()
        for row in subset:
            result = subprocess.run(
                [args.harper.resolve(), "lint", "--format", "json", "--quiet", "--dialect", "us",
                 "--user-dict-path", dictionary, "--file-dict-path", temporary],
                input=row["original"], text=True, capture_output=True, timeout=30,
            )
            report = json.loads(result.stdout)
            if len(report) != 1 or result.returncode not in (0, 1):
                raise RuntimeError(result.stderr)
            row["harper"] = report[0]["lints"]
            row["macos_proofreading"] = apple_findings[row["id"]]

    output = DATA / "product_results.json"
    output.write_text(json.dumps({"harper": harper_version, "macos": apple_version,
                                  "cases": subset}, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved {len(subset)} product comparisons to {output}.")


if __name__ == "__main__":
    main()
