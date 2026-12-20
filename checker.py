"""Dictionary candidate generation and conservative, contextual ranking.

Pipeline for each word token (see SpellChecker.analyze):

1. Protect: skip glossary terms, user glossary entries, capitalised given names,
   short or known all-caps abbreviations, URLs, e-mail addresses and tokens
   that contain digits.
2. Detect: a word missing from the vocabulary is a non-word error. A word that
   is in the vocabulary but belongs to a confusion set (their/there/they're,
   plain/plane, ...) is a possible real-word error.
3. Generate candidates: all dictionary words one insertion, deletion,
   substitution or adjacent transposition away. If none exist, fall back to
   two-edit words and Soundex (same-sound) words. Real-word errors take the
   other members of their confusion set.
4. Rank: score = 0.45 * ln(1 + corpus frequency) + context evidence from the
   left and right bigrams, plus a bonus for curated phrases (context_score).
5. Decide: preselect the winner only when the evidence is strong and clearly
   ahead of the runner-up. Otherwise the interface defaults to "Keep original".

All counts come from the Brown Corpus (data/model.json, built by build_model.py).
"""
import json
import math
import re
import string
from functools import lru_cache
from pathlib import Path

# A word is a run of letters, optionally joined by apostrophes (don't, it's).
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
# URLs, e-mail addresses and identifiers with digits (INC-2041, v2) are never checked.
PROTECTED_TOKEN = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[\w]*[0-9][\w]*\b", re.I)
# Context never crosses these characters, so neighbours stay within one clause.
BOUNDARY = re.compile(r"[.!?;:\n]")
DATA = Path(__file__).parent / "data"
# Real-word confusion sets. A valid word from one of these groups is checked
# against the other members of its group using context evidence.
CONFUSIONS = [
    "affect effect", "form from", "loose lose", "plain plane", "quiet quite",
    "brake break", "weather whether", "their there they're", "to too two",
    "than then", "hear here", "accept except", "principal principle", "its it's",
    "your you're", "desert dessert",
]
CONFUSION_MAP = {word: group.split() for group in CONFUSIONS for word in group.split()}
GLOSSARY = set((DATA / "glossary.txt").read_text().lower().split())
PHRASES = set((DATA / "context.txt").read_text().lower().splitlines())
MODERN_WORDS = set((DATA / "modern_words.txt").read_text().split())
GIVEN_NAMES = set((DATA / "given_names.txt").read_text().split())
# Ranking parameters. The technical report ("Ranking parameters and
# sensitivity") explains each value and how the results change when it moves.
SUPPLEMENTAL_FREQUENCY = 16  # prior count for modern words absent from Brown (e.g. "email")
PHRASE_BONUS = 6.0           # a curated phrase is decisive evidence on its own
CONTEXT_MARGIN = 0.65        # minimum lead over the runner-up before preselecting
FALLBACK_BUDGET = 10         # two-edit/Soundex searches allowed per request (bounds latency)
# Topic cue for plain/plane: an aviation word plus a boarding verb before
# "the plain" is evidence the bigram window (one word each side) cannot see.
AIR_TRAVEL = {"aircraft", "airline", "airlines", "airplane", "airport", "aviation", "copilot", "flight", "pilot", "pilots", "runway"}
BOARDING_VERBS = {"board", "boarded", "boarding", "disembarked", "enter", "entered", "exit", "exited", "leave", "leaves", "leaving", "left"}
DETERMINERS = {"a", "an", "her", "his", "our", "the", "their", "this", "your"}


def normalize(word):
    """Lower-case a token and use a straight apostrophe for lookup."""
    return word.lower().replace("’", "'")


def match_case(replacement, original):
    """Give the replacement the original's capitalisation and apostrophe style."""
    if original.isupper():
        replacement = replacement.upper()
    elif original[:1].isupper():
        replacement = replacement[:1].upper() + replacement[1:]
    if "’" in original:
        replacement = replacement.replace("'", "’")
    return replacement


def soundex(word):
    """Four-character Soundex code used for phonetic candidate lookup."""
    codes = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"),
             **dict.fromkeys("dt", "3"), "l": "4", **dict.fromkeys("mn", "5"), "r": "6"}
    word = word.lower()
    if not word:
        return ""
    result, last = word[0].upper(), codes.get(word[0], "")
    for letter in word[1:]:
        code = codes.get(letter, "")
        if code and code != last:
            result += code
        if letter not in "hw":
            last = code
    return (result + "000")[:4]


def edits_of(word):
    """All strings one insertion, deletion, substitution or transposition away."""
    result = set()
    for left, right in [(word[:i], word[i:]) for i in range(len(word) + 1)]:
        if right:
            result.add(left + right[1:])  # deletion
            result.update(left + letter + right[1:] for letter in string.ascii_lowercase)  # substitution
        if len(right) > 1:
            result.add(left + right[1] + right[0] + right[2:])  # adjacent transposition
        result.update(left + letter + right for letter in string.ascii_lowercase)  # insertion
    return result


def token_matches(text):
    """Yield word matches in order, skipping any inside a protected token."""
    excluded = iter(PROTECTED_TOKEN.finditer(text))
    span = next(excluded, None)
    for match in WORD.finditer(text):
        while span and span.end() <= match.start():
            span = next(excluded, None)
        if span is None or match.end() <= span.start():
            yield match


def apply_edits(text, edits):
    """Apply non-overlapping edits with Python's code-point offsets."""
    parts, end = [], 0
    for edit in edits:
        parts.extend((text[end:edit["start"]], edit["replacement"]))
        end = edit["end"]
    return "".join((*parts, text[end:]))


class SpellChecker:
    """Contextual spell checker over Brown Corpus unigram and bigram counts.

    ``analyze`` returns every issue with ranked alternatives for the interface.
    ``correct`` applies only the preselected recommendations and is used for
    batch evaluation. ``baseline=True`` switches both to the conventional
    dictionary checker: flag unknown words, pick the most frequent one-edit word.
    """

    def __init__(self):
        # Vocabulary = Brown words + project glossary + confusion-set words + modern terms.
        # Soundex index: code -> words, for the phonetic fallback.
        model = json.loads((DATA / "model.json").read_text())
        self.counts = model["unigrams"]
        self.bigrams = model["bigrams"]
        self.vocabulary = self.counts.keys() | GLOSSARY | CONFUSION_MAP.keys() | MODERN_WORDS
        self.by_sound = {}
        for entry in self.vocabulary:
            self.by_sound.setdefault(soundex(entry), set()).add(entry)

    @lru_cache(maxsize=4096)
    def one_edit_candidates(self, word):
        """Dictionary words at edit distance 1 (the first and preferred tier)."""
        return frozenset(edits_of(word) & self.vocabulary - {word})

    @lru_cache(maxsize=4096)
    def fallback_candidates(self, word):
        """Two-edit and same-sound words, used only when no one-edit word exists.

        Restricting this second tier to words with no one-edit neighbour is how
        lexical similarity enters the ranking: a closer word always wins over a
        more distant one. Same-sound words must also be within two edits, so
        Soundex narrows the search rather than adding unrelated words.
        """
        if not 5 <= len(word) <= 12:
            return frozenset()
        two_edits = set()
        for first in edits_of(word):
            two_edits |= edits_of(first)
        phonetic = {entry for entry in self.by_sound.get(soundex(word), ())
                    if abs(len(entry) - len(word)) <= 1}
        near = (two_edits & self.vocabulary) | (phonetic & two_edits)
        return frozenset(near - {word})

    def context_score(self, word, left, right, plane_context=False):
        """Context evidence for ``word`` between its left and right neighbours.

        For each neighbouring pair, ln(1 + 300 * bigram / (unigram + 30)).
        Dividing by the word's own count favours characteristic pairs over
        merely frequent words, and the +30 stops rare words from producing
        spikes. A curated phrase adds PHRASE_BONUS. ``plane_context`` adds the
        aviation topic cue described at AIR_TRAVEL.
        """
        pairs = (f"{left} {word}", f"{word} {right}")
        corpus = sum(
            math.log1p(300 * self.bigrams.get(pair, 0)
                       / (self.counts.get(word, 0) + 30))
            for pair in pairs
        )
        phrase_bonus = PHRASE_BONUS * any(pair in PHRASES for pair in pairs)
        topic_bonus = 3.0 if word == "plane" and plane_context else 0.0
        return corpus + phrase_bonus + topic_bonus

    def frequency(self, word):
        """Brown count, or a small prior for curated modern words."""
        return self.counts.get(word, SUPPLEMENTAL_FREQUENCY if word in MODERN_WORDS else 0)

    def analyze(self, text, baseline=False, glossary=""):
        """Return one issue dict per flagged word, in text order.

        Each issue has start/end offsets, the original word, kind ("Spelling"
        or "Context"), up to five scored alternatives, the recommendation (None
        when evidence is weak) and a human-readable reason.
        """
        custom = GLOSSARY | {normalize(match.group()) for match in WORD.finditer(glossary)}
        tokens = list(token_matches(text))
        words = [normalize(token.group()) for token in tokens]
        findings = []
        sentence_start = 0
        fallback_budget = FALLBACK_BUDGET
        for i, token in enumerate(tokens):
            original = token.group()
            word = words[i]
            previous = tokens[i - 1] if i else None
            following = tokens[i + 1] if i + 1 < len(tokens) else None
            if previous and BOUNDARY.search(text[previous.end():token.start()]):
                previous = None
            if following and BOUNDARY.search(text[token.end():following.start()]):
                following = None
            if previous is None:
                sentence_start = i
            # Step 1: protected words are never flagged.
            if word in custom or len(word) > 35:
                continue
            if original[0].isupper() and word in GIVEN_NAMES:
                continue
            if original.isupper() and (len(word) <= 3 or word in self.vocabulary):
                continue
            # Steps 2-3: detect the error type and generate candidates.
            if word in self.vocabulary:
                if baseline or word not in CONFUSION_MAP:
                    continue
                candidates = set(CONFUSION_MAP[word]) - {word}
                kind = "Context"
            else:
                candidates = self.one_edit_candidates(word)
                if not candidates and fallback_budget:
                    fallback_budget -= 1
                    candidates = self.fallback_candidates(word)
                kind = "Spelling"

            # Step 4: rank. The baseline uses frequency only (weight 1, no context).
            left = words[i - 1] if previous else ""
            right = words[i + 1] if following else ""
            plane_context = (
                not baseline and word in {"plane", "plain"} and left in DETERMINERS
                and i - sentence_start >= 3 and words[i - 2] in BOARDING_VERBS
                and not AIR_TRAVEL.isdisjoint(words[max(sentence_start, i - 7):i - 2])
            )
            frequency_weight = 1 if baseline else 0.45
            evidence = {candidate: 0 if baseline else self.context_score(candidate, left, right, plane_context)
                        for candidate in candidates | {word}}
            ranked = sorted(
                [(frequency_weight * math.log1p(self.frequency(candidate)) + evidence[candidate], candidate)
                 for candidate in candidates],
                key=lambda pair: (-pair[0], pair[1]),
            )
            # A valid word is only flagged when an alternative beats it by 1.65 overall
            # and by 1.65 in context evidence alone (frequency must not decide it).
            if kind == "Context":
                original_score =frequency_weight * math.log1p(self.frequency(word)) + evidence[word]
                if (not ranked or ranked[0][0] - original_score < 1.65
                        or evidence[ranked[0][1]] - evidence[word] < 1.65):
                    continue
            if kind == "Spelling" and original[0].isupper() and not ranked:
                continue
            if not ranked and baseline:
                findings.append({"start": token.start(), "end": token.end(), "original": original,
                                 "kind": kind, "alternatives": [], "recommended": None,
                                 "reason": "Word is absent from the dictionary."})
                continue
            options = [{"text": match_case(candidate, original), "score": round(score, 2)}
                       for score, candidate in ranked[:5]]
            margin = ranked[0][0] - ranked[1][0] if len(ranked) > 1 else math.inf
            # Step 5: preselect only with support, a clear margin, no competing
            # well-supported meaning and no bare short word with several readings.
            # Capitalised unknown words need context evidence because they may be names.
            if ranked:
                winner = ranked[0][1]
                context = evidence[winner]
                competing_meaning = any(
                    evidence[candidate] >= 2 and evidence[candidate] >= context - CONTEXT_MARGIN
                    for _, candidate in ranked[1:]
                )
                short_ambiguous_word = (
                    len(word) <= 3 and left in DETERMINERS and not right
                    and len(ranked) > 1 and not self.is_transposition(word, winner)
                    and f"{left} {winner}" not in PHRASES
                )
                supported = (context >= 2 or self.frequency(winner) >= 8
                             or (len(ranked) == 1 and self.frequency(winner) >= 4))
                if original.isupper():
                    supported = context >= 2
                elif original.istitle() and kind == "Spelling":
                    supported = context >= 2 or (supported and len(ranked) == 1
                                                 and self.frequency(winner) >= 4
                                                 and self.is_transposition(word, winner))
                confident = baseline or (supported and margin >= CONTEXT_MARGIN
                                         and not competing_meaning and not short_ambiguous_word)
            else:
                confident = False
            reason = "No supported single-edit candidate. The word is kept."
            if options:
                best_score, best = ranked[0]
                reason = (f"'{match_case(best, original)}' scores {best_score:.2f}"
                          + (f", {margin:.2f} above the runner-up" if len(ranked) > 1 else "")
                          + f". Corpus count {self.counts.get(best, 0)}, context evidence {evidence[best]:.2f}.")
                if kind == "Context":
                    reason += " The written word is valid, but this alternative fits its neighbors better."
                if not confident:
                    reason += " Evidence is weak, so the original is kept by default."
            findings.append({
                "start": token.start(), "end": token.end(), "original": original, "kind": kind,
                "alternatives": options, "recommended": options[0]["text"] if confident else None,
                "reason": reason,
            })
        return findings

    @staticmethod
    def is_transposition(word, candidate):
        """True if candidate is word with two adjacent letters swapped."""
        return any(word[:i] + word[i + 1] + word[i] + word[i + 2:] == candidate
                   for i in range(len(word) - 1))

    def correct(self, text, baseline=False):
        """Apply only the preselected recommendations (used for batch evaluation)."""
        edits = [{"start": issue["start"], "end": issue["end"],
                  "replacement": issue["recommended"]}
                 for issue in self.analyze(text, baseline=baseline) if issue["recommended"]]
        return apply_edits(text, edits)
