"""Three deliberately narrow grammar rules used in the correction-order experiment.

Rules: subject-verb agreement for personal pronouns, a/an selection by sound,
and plural agreement after quantifiers such as "many" and "several".

Every rule works on two adjacent word tokens and changes exactly one token, so a corrected
sentence always has the same number of words as the input. ``evaluate.py`` relies on this.
"""
import re
from checker import apply_edits, match_case, normalize, token_matches

# --- Rule 1: subject-verb agreement -------------------------------------------------------
# pronoun -> {wrong verb form: right verb form}. Only pronouns are handled because they have
# unambiguous person and number, so no parser is needed.
AGREEMENT = {
    "i": {"are": "am", "is": "am", "has": "have", "does": "do"},
    "you": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "they": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "we": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
}
for pronoun in ("he", "she", "it"):
    AGREEMENT[pronoun] = {"am": "is", "are": "is", "have": "has", "do": "does"}

# --- Rule 2: a / an by pronunciation ------------------------------------------------------
VOWEL_SOUND = ("honest", "honor", "hour", "heir")      # silent h: "an hour"
CONSONANT_SOUND = ("one", "once", "euro", "use", "usab", "usual", "uniform", "union", "unique",
                   "unit", "univers", "ufo")           # vowel letter, "y" or "w" sound: "a unit"
VOWEL_INITIALS = frozenset("AEFHILMNORSX")             # letters spoken with a vowel sound: "an MBA"
SPELLED_OUT_MAX = 4                                    # all-caps words up to this length are spelled out
WORD_ACRONYMS = {"NASA", "NATO", "UNESCO", "ASCII", "SCUBA", "LASER", "RADAR"}  # read as words

# --- Rule 3: plural agreement after a quantifier -----------------------------------------
# Verbs after which a pronoun is an object, not a subject: "make it do" is correct.
OBJECT_CONTEXT = {"make", "makes", "made", "let", "lets", "help", "helps", "see", "watch"}
PLURAL_QUANTIFIERS = {"many", "several", "few", "both", "these", "those"}
# The word after the noun must be one of these (or end in "ed"), which shows the noun is the head
# of its phrase. This keeps "few good options" unchanged, where "good" is an adjective.
PLURAL_CONTEXT_WORDS = {"in", "on", "at", "of", "for", "from", "to", "last", "yesterday", "today",
                        "are", "were", "have", "had", "this", "that", "and", "before", "after"}
MIN_PLURAL_COUNT = 5   # the plural must occur this often in the corpus, so "datas" is never produced


def correct_grammar(text, vocabulary, counts=None):
    """Return ``text`` with the three grammar rules applied once, left to right.

    ``vocabulary`` is the spell checker's word set. The a/an rule only fires before a word the
    checker recognizes, so an unrepaired typo is not used to choose the article. ``counts`` is
    the corpus frequency table used by the plural rule. Passing ``None`` disables that rule.
    """
    matches = list(token_matches(text))
    edits = []
    for index, (first, second) in enumerate(zip(matches, matches[1:])):
        # Only look at word pairs separated by spaces on the same line.
        if not re.fullmatch(r"[^\S\n]+", text[first.end():second.start()]):
            continue
        left, right = normalize(first.group()), normalize(second.group())

        # Rule 1. Look up the verb for this pronoun. Skip "make it do" style objects and
        # coordinated subjects such as "he and I are".
        verb = AGREEMENT.get(left, {}).get(right)
        if verb and index >= 1 and normalize(matches[index - 1].group()) in OBJECT_CONTEXT:
            verb = None
        if verb and index >= 2:
            previous, conjunction = matches[index - 2:index]
            if (normalize(conjunction.group()) == "and"
                    and text[previous.end():conjunction.start()].isspace()
                    and text[conjunction.end():first.start()].isspace()):
                verb = None
        target, replacement = second, verb

        # Rule 2. The article is the token that changes, chosen from the next word's sound.
        if left in {"a", "an"} and (right in vocabulary or second.group().isupper()):
            if second.group().isupper() and len(second.group()) <= SPELLED_OUT_MAX and second.group() not in WORD_ACRONYMS:
                vowel_sound = second.group()[0] in VOWEL_INITIALS      # initialism, spelled out
            elif right.startswith(VOWEL_SOUND):
                vowel_sound = True
            elif right.startswith(CONSONANT_SOUND):
                vowel_sound = False
            else:
                vowel_sound = right[0] in "aeiou"
            target = first
            replacement = "an" if vowel_sound else "a"
            if replacement == left:
                continue

        # Rule 3. Peek at the word after the noun to confirm the noun ends its phrase.
        upcoming = None
        if index + 2 < len(matches) and re.fullmatch(r"[^\S\n]+", text[second.end():matches[index + 2].start()]):
            upcoming = normalize(matches[index + 2].group())
        head_noun_position = (upcoming is None or upcoming in PLURAL_CONTEXT_WORDS
                              or upcoming.endswith("ed"))
        if (counts is not None and left in PLURAL_QUANTIFIERS and right.isalpha()
                and head_noun_position and not right.endswith("s")
                and counts.get(right + "s", 0) >= MIN_PLURAL_COUNT):
            target, replacement = second, right + "s"

        if replacement:
            original = target.group()
            if original == "A" and replacement == "an":
                replacement = "An"
            else:
                replacement = match_case(replacement, original)
            edits.append({"start": target.start(), "end": target.end(),
                          "replacement": replacement})
    return apply_edits(text, edits)


def compare_orders(text, checker):
    """Run both correction strategies and keep the intermediate sentence of each.

    Returns ``{strategy: (after_first_stage, final)}``. Each component runs exactly once per
    strategy, so the comparison isolates the effect of order.
    """
    spelling = checker.correct(text)
    grammar = correct_grammar(text, checker.vocabulary, checker.counts)
    return {
        "spell_then_grammar": (spelling, correct_grammar(spelling, checker.vocabulary, checker.counts)),
        "grammar_then_spell": (grammar, checker.correct(grammar)),
    }
