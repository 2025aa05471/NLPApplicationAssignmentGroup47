"""Dictionary candidate generation and conservative, contextual ranking.

Pipeline for every word token (see ``SpellChecker.analyze``):

1. Tokenize and skip protected spans (URLs, e-mail addresses, identifiers with digits).
2. Skip words that are protected: glossary terms, capitalized given names, short acronyms.
3. Decide the error type. A word missing from the vocabulary is a non-word ("Spelling").
   A valid word that belongs to a confusion group (their/there, to/too) is a possible
   real-word error ("Context").
4. Generate candidates: one edit away (insertion, deletion, substitution, transposition),
   with a bounded two-edit and Soundex fallback when nothing is one edit away.
5. Score each candidate from word frequency plus Brown Corpus bigram evidence for the
   left and right neighbors, and a phrase-list bonus.
6. Recommend the top candidate only when it passes the confidence rules. Otherwise the
   original word is kept and the alternatives are still shown to the user.
"""
import json
import math
import re
import string
from functools import lru_cache
from pathlib import Path

# A word is letters with optional internal apostrophes ("don't"). Digits and underscores end a word.
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
# Spans that are never spell-checked: URLs, e-mail addresses, and tokens that contain a digit.
PROTECTED_TOKEN = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[\w]*[0-9][\w]*\b", re.I)
# Punctuation that ends a sentence or clause. Bigram context never crosses it.
BOUNDARY = re.compile(r"[.!?;:\n]")
DATA = Path(__file__).parent / "data"

# Groups of valid words that writers commonly swap. A word in a group is re-scored against
# the other members, which is how real-word errors ("to expensive") are detected.
CONFUSIONS = [
    "affect effect", "form from", "loose lose", "plain plane", "quiet quite",
    "brake break", "weather whether", "their there they're", "to too two",
    "than then", "hear here", "accept except", "principal principle", "its it's",
    "your you're", "desert dessert",
]
CONFUSION_MAP = {word: group.split() for group in CONFUSIONS for word in group.split()}

# Word lists loaded once at import time. See data/BROWN-README.txt for the corpus notice.
GLOSSARY = set((DATA / "glossary.txt").read_text().lower().split())       # domain terms never flagged
PHRASES = set((DATA / "context.txt").read_text().lower().splitlines())    # curated "word word" pairs
MODERN_WORDS = set((DATA / "modern_words.txt").read_text().split())       # modern terms missing from Brown (1961)
GIVEN_NAMES = set((DATA / "given_names.txt").read_text().split())         # capitalized names are not errors

# --- Ranking parameters (heuristic; the report justifies each value) -----------------------
SUPPLEMENTAL_FREQUENCY = 16   # prior count for MODERN_WORDS that Brown does not contain
PHRASE_BONUS = 6.0            # added when a neighboring pair is in the curated phrase list
CONTEXT_MARGIN = 0.65         # minimum lead over the runner-up before a candidate is preselected
CONTEXT_GAIN = 1.65           # minimum score and context gain a real-word alternative needs over the written word
FREQUENCY_WEIGHT = 0.45       # weight of ln(1 + frequency) against context evidence (the baseline uses 1)
FALLBACK_BUDGET = 10          # maximum expensive two-edit searches per request (bounds latency)

# --- Topic cue for plane/plain ----------------------------------------------------------
# Brown has few travel sentences, so bigram evidence cannot separate "boarded the plane" from
# "crossed the plain". A hand-written cue adds TOPIC_BONUS to "plane" when the sentence
# (1) contains an air-travel word anywhere and (2) has a boarding or exit verb up to
# TOPIC_VERB_WINDOW words before the noun. Both conditions are required, so "cattle grazed on
# the plain near the airport" is left alone. The cue is evaluated on sentences that were not
# used to tune it in tests/test_checker.py and in the report's ablation.
TOPIC_BONUS = 3.0
TOPIC_VERB_WINDOW = 3
AIR_TRAVEL = {"aircraft", "airline", "airlines", "airplane", "airport", "aviation", "copilot", "flight",
              "pilot", "pilots", "runway", "gate", "passengers", "crew"}
BOARDING_VERBS = {"board", "boarded", "boarding", "disembarked", "enter", "entered", "exit", "exited",
                  "leave", "leaves", "leaving", "left", "flew", "fly", "flying"}
# Words that typically sit between a verb and its noun. Used by the short-word safeguard below.
DETERMINERS = {"a", "an", "her", "his", "our", "the", "their", "this", "your"}


def normalize(word):
    """Lowercase a word and map the typographic apostrophe to a plain one for lookups."""
    return word.lower().replace("’", "'")


def match_case(replacement, original):
    """Give ``replacement`` the capitalization style of ``original`` (UPPER, Title or lower)."""
    if original.isupper():
        replacement = replacement.upper()
    elif original[:1].isupper():
        replacement = replacement[:1].upper() + replacement[1:]
    if "’" in original:
        replacement = replacement.replace("'", "’")
    return replacement


def soundex(word):
    """Four-character Soundex code used for phonetic candidate lookup."""
    # Letters that sound alike share a digit. Vowels, h, w and y carry no digit.
    codes = {**dict.fromkeys("bfpv", "1"), **dict.fromkeys("cgjkqsxz", "2"),
             **dict.fromkeys("dt", "3"), "l": "4", **dict.fromkeys("mn", "5"), "r": "6"}
    word = word.lower()
    if not word:
        return ""
    result, last = word[0].upper(), codes.get(word[0], "")
    for letter in word[1:]:
        code = codes.get(letter, "")
        if code and code != last:      # collapse adjacent letters with the same code
            result += code
        if letter not in "hw":         # h and w do not separate identical codes
            last = code
    return (result + "000")[:4]


def edits_of(word):
    """All strings one insertion, deletion, substitution or transposition away."""
    result = set()
    for left, right in [(word[:i], word[i:]) for i in range(len(word) + 1)]:
        if right:
            result.add(left + right[1:])                                            # deletion
            result.update(left + letter + right[1:] for letter in string.ascii_lowercase)  # substitution
        if len(right) > 1:
            result.add(left + right[1] + right[0] + right[2:])                      # transposition
        result.update(left + letter + right for letter in string.ascii_lowercase)   # insertion
    return result


def token_matches(text):
    """Yield word matches in ``text`` that do not overlap a protected span."""
    excluded = iter(PROTECTED_TOKEN.finditer(text))
    span = next(excluded, None)
    for match in WORD.finditer(text):
        # Advance to the first protected span that could still overlap this word.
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
    """Detects non-word and real-word errors and ranks correction candidates."""

    def __init__(self):
        model = json.loads((DATA / "model.json").read_text())
        self.counts = model["unigrams"]    # word -> Brown Corpus frequency
        self.bigrams = model["bigrams"]    # "w1 w2" -> count (pairs seen at least twice)
        self.vocabulary = self.counts.keys() | GLOSSARY | CONFUSION_MAP.keys() | MODERN_WORDS
        # Soundex index for the phonetic fallback.
        self.by_sound = {}
        for entry in self.vocabulary:
            self.by_sound.setdefault(soundex(entry), set()).add(entry)

    @lru_cache(maxsize=4096)
    def one_edit_candidates(self, word):
        """Dictionary words exactly one edit away (the main candidate source)."""
        return frozenset(edits_of(word) & self.vocabulary - {word})

    @lru_cache(maxsize=4096)
    def fallback_candidates(self, word):
        """Two-edit and same-sound words, used only when no one-edit word exists."""
        if not 5 <= len(word) <= 12:       # short words explode into noise, long words cost too much
            return frozenset()
        two_edits = set()
        for first in edits_of(word):
            two_edits |= edits_of(first)
        phonetic = {entry for entry in self.by_sound.get(soundex(word), ())
                    if abs(len(entry) - len(word)) <= 1}
        near = (two_edits & self.vocabulary) | (phonetic & two_edits)
        return frozenset(near - {word})

    def context_score(self, word, left, right, topic_cue=False):
        """Context evidence for ``word`` between neighbors ``left`` and ``right``.

        corpus bigram term : ln(1 + 300 * count(pair) / (count(word) + 30)), summed over the
                             left pair and the right pair. Dividing by the word's own count
                             rewards characteristic pairs rather than merely common words.
        phrase bonus       : PHRASE_BONUS when either pair is in data/context.txt.
        topic bonus        : TOPIC_BONUS for "plane" when ``topic_cue`` is true.
        """
        pairs = (f"{left} {word}", f"{word} {right}")
        corpus = sum(
            math.log1p(300 * self.bigrams.get(pair, 0)
                       / (self.counts.get(word, 0) + 30))
            for pair in pairs
        )
        phrase_bonus = PHRASE_BONUS * any(pair in PHRASES for pair in pairs)
        topic_bonus = TOPIC_BONUS if word == "plane" and topic_cue else 0.0
        return corpus + phrase_bonus + topic_bonus

    def frequency(self, word):
        """Corpus count, with a fixed prior for modern words that Brown lacks."""
        return self.counts.get(word, SUPPLEMENTAL_FREQUENCY if word in MODERN_WORDS else 0)

    @staticmethod
    def air_travel_cue(words, sentence_ids, i):
        """True when token ``i`` follows a boarding verb inside an air-travel sentence.

        Needs both an air-travel word anywhere in the same sentence and a boarding or exit
        verb within TOPIC_VERB_WINDOW words before the token.
        """
        start, stop = max(0, i - TOPIC_VERB_WINDOW - 1), max(0, i - 1)   # skip the word right before i (the determiner)
        window, window_ids = words[start:stop], sentence_ids[start:stop]
        verb_before = any(w in BOARDING_VERBS and s == sentence_ids[i] for w, s in zip(window, window_ids))
        air_travel = any(w in AIR_TRAVEL and sentence_ids[j] == sentence_ids[i]
                         for j, w in enumerate(words) if j != i)
        return verb_before and air_travel

    def analyze(self, text, baseline=False, glossary=""):
        """Return one finding per suspect word.

        ``baseline=True`` reproduces the conventional dictionary checker used for comparison:
        non-words only, most frequent one-edit candidate, no context, no abstention.
        ``glossary`` is extra user-supplied vocabulary that must not be flagged.

        Each finding has ``start``/``end`` offsets, ``original``, ``kind`` ("Spelling" or
        "Context"), ranked ``alternatives`` with scores, ``recommended`` (None when the
        original is kept) and a human-readable ``reason``.
        """
        custom = GLOSSARY | {normalize(match.group()) for match in WORD.finditer(glossary)}
        tokens = list(token_matches(text))
        words = [normalize(token.group()) for token in tokens]
        # sentence_ids[i] identifies the sentence of token i. Neighbors and cues stay inside it.
        sentence_ids, sentence = [], 0
        for i, token in enumerate(tokens):
            if i and BOUNDARY.search(text[tokens[i - 1].end():token.start()]):
                sentence += 1
            sentence_ids.append(sentence)
        findings = []
        fallback_budget = FALLBACK_BUDGET
        for i, token in enumerate(tokens):
            original = token.group()
            word = words[i]
            # Neighbor words count as context only when no sentence boundary separates them.
            previous = tokens[i - 1] if i else None
            following = tokens[i + 1] if i + 1 < len(tokens) else None
            if previous and BOUNDARY.search(text[previous.end():token.start()]):
                previous = None
            if following and BOUNDARY.search(text[token.end():following.start()]):
                following = None
            # --- Protections: leave these words untouched -------------------------------
            if word in custom or len(word) > 35:
                continue
            if original[0].isupper() and word in GIVEN_NAMES:
                continue
            if original.isupper() and (len(word) <= 3 or word in self.vocabulary):
                continue
            # --- Choose the error type and the candidate set -----------------------------
            if word in self.vocabulary:
                # A valid word is only reconsidered when it belongs to a confusion group.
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
            left = words[i - 1] if previous else ""
            right = words[i + 1] if following else ""
            topic_cue = (not baseline and word in {"plane", "plain"}
                         and self.air_travel_cue(words, sentence_ids, i))
            # --- Score candidates --------------------------------------------------------
            # The baseline uses frequency only. The contextual checker halves the frequency
            # weight so that neighboring words can outvote a merely common candidate.
            frequency_weight = 1 if baseline else FREQUENCY_WEIGHT
            evidence = {candidate: 0 if baseline else self.context_score(candidate, left, right, topic_cue)
                        for candidate in candidates | {word}}
            ranked = sorted(
                [(frequency_weight * math.log1p(self.frequency(candidate)) + evidence[candidate], candidate)
                 for candidate in candidates],
                key=lambda pair: (-pair[0], pair[1]),
            )
            # A real-word alternative must beat the written word clearly, in total and in context.
            if kind == "Context":
                original_score = frequency_weight * math.log1p(self.frequency(word)) + evidence[word]
                if (not ranked or ranked[0][0] - original_score < CONTEXT_GAIN
                        or evidence[ranked[0][1]] - evidence[word] < CONTEXT_GAIN):
                    continue
            # Unknown capitalized words are probably proper nouns. Ignore them with no candidates.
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
            # --- Decide whether the top candidate is trustworthy enough to preselect -----
            if ranked:
                winner = ranked[0][1]
                context = evidence[winner]
                # Another candidate with comparable context support means the choice is ambiguous.
                competing_meaning = any(
                    evidence[candidate] >= 2 and evidence[candidate] >= context - CONTEXT_MARGIN
                    for _, candidate in ranked[1:]
                )
                # A short unknown word after a determiner at the end of a clause is too ambiguous.
                short_ambiguous_word = (
                    len(word) <= 3 and left in DETERMINERS and not right
                    and len(ranked) > 1 and not self.is_transposition(word, winner)
                    and f"{left} {winner}" not in PHRASES
                )
                # Evidence is enough if context supports it, or the winner is a common word,
                # or it is the only candidate and reasonably frequent.
                supported = (context >= 2 or self.frequency(winner) >= 8
                             or (len(ranked) == 1 and self.frequency(winner) >= 4))
                # Capitalized words are more likely names, so they need stronger evidence.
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
            # --- Explanation shown on the suggestion card --------------------------------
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
        """True when ``candidate`` is ``word`` with one adjacent pair of letters swapped."""
        return any(word[:i] + word[i + 1] + word[i] + word[i + 2:] == candidate
                   for i in range(len(word) - 1))

    def correct(self, text, baseline=False):
        """Return ``text`` with every preselected recommendation applied (batch mode)."""
        edits = [{"start": issue["start"], "end": issue["end"],
                  "replacement": issue["recommended"]}
                 for issue in self.analyze(text, baseline=baseline) if issue["recommended"]]
        return apply_edits(text, edits)
