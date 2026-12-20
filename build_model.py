"""Build the bundled word counts from NLTK's Brown Corpus archive."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

# Brown files are named brown/cXNN (for example brown/ca01). Other archive members are ignored.
WORD = re.compile(r"[a-z]+(?:'[a-z]+)*")
SOURCE_FILE = re.compile(r"brown/c[a-z][0-9]{2}")
OUTPUT = Path(__file__).parent / "data" / "model.json"


def build(archive):
    """Count lower-case words and adjacent word pairs in the tagged Brown Corpus files.

    A pair is never counted across a non-word token such as punctuation. Pairs seen only once
    are dropped to keep the bundled model small.
    """
    unigrams, bigrams = Counter(), Counter()
    with ZipFile(archive) as corpus:
        sources = sorted(name for name in corpus.namelist() if SOURCE_FILE.fullmatch(name))
        if not sources:
            raise ValueError("The archive does not contain tagged Brown Corpus files.")
        for name in sources:
            for line in corpus.read(name).decode("ascii", errors="replace").splitlines():
                previous = None
                for tagged in line.split():
                    term = tagged.rsplit("/", 1)[0].lower()
                    if not WORD.fullmatch(term):
                        previous = None
                        continue
                    unigrams[term] += 1
                    if previous:
                        bigrams[f"{previous} {term}"] += 1
                    previous = term
    return {"unigrams": dict(unigrams),
            "bigrams": {pair: count for pair, count in bigrams.items() if count >= 2}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    arguments = parser.parse_args()
    model = build(arguments.archive)
    OUTPUT.write_text(json.dumps(model, sort_keys=True, separators=(",", ":")) + "\n")
    print(f"Saved {len(model['unigrams']):,} words and {len(model['bigrams']):,} word pairs.")
