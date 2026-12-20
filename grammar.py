"""Three deliberately narrow grammar rules used in the correction-order experiment.

Rules (each looks at two adjacent words, plus a little context):

1. Subject-verb agreement: a personal pronoun followed by a form of be, have
   or do ("She have" -> "She has"). Skipped after causative or perception verbs
   ("make it do") and in coordinated subjects ("he and I are").
2. Indefinite articles: a/an chosen by the sound of the next word, with
   exceptions for silent h ("an hour"), consonant-sounding u/eu/o ("a uniform"),
   letter-by-letter initialisms ("an MBA") and acronyms read as words ("a NASA lab").
3. Plural agreement after quantifiers: many/several/few/both/these/those +
   singular noun -> plural, only when the plural is attested in the corpus and
   the noun is in head position ("several book last year" -> "several books").

The rules work on surface tokens with no POS tagger, which keeps every edit
traceable but is also their main limitation (see the technical report).
"""
import re

from checker import apply_edits, match_case, normalize, token_matches

# pronoun -> {wrong verb form: correct form}
AGREEMENT = {
    "i": {"are": "am", "is": "am", "has": "have", "does": "do"},
    "you": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "they": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "we": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
}
for pronoun in ("he", "she", "it"):
    AGREEMENT[pronoun] = {"am": "is", "are": "is", "have": "has", "do": "does"}
# Spelling-to-sound exceptions for a/an (matched as word prefixes).
VOWEL_SOUND = ("honest", "honor", "hour", "heir")
CONSONANT_SOUND = ("one", "once", "euro", "use", "usab", "usual", "uniform", "union", "unique", "unit", "univers", "ufo")
# Letters whose spoken name starts with a vowel sound (eff, aitch, em, ess, ...).
VOWEL_INITIALS = frozenset("AEFHILMNORSX")
# After these verbs the pronoun is an object followed by a bare infinitive ("let it do").
OBJECT_CONTEXT = {"make", "makes", "made", "let", "lets", "help", "helps", "see", "watch"}
PLURAL_QUANTIFIERS = {"many", "several", "few", "both", "these", "those"}
SPELLED_OUT_MAX = 4  # all-caps words up to this length are read letter by letter...
WORD_ACRONYMS = {"NASA", "NATO", "UNESCO", "ASCII", "SCUBA", "LASER", "RADAR"}  # ...except these
# Words that can follow a head noun. The plural rule fires only before one of
# these (or a sentence end / past-tense verb), so "few good options" is left alone.
PLURAL_CONTEXT_WORDS = {"in", "on", "at", "of", "for", "from", "to", "last", "yesterday", "today",
                        "are", "were", "have", "had", "this", "that", "and", "before", "after"}


def correct_grammar(text, vocabulary, counts=None):
    """Apply the three rules once, left to right, and return the corrected text.

    ``vocabulary`` decides whether the word after a/an is a known word (an
    unknown misspelling is left alone). ``counts`` (Brown unigrams) enables the
    plural rule; pass None to disable it.
    """
    matches = list(token_matches(text))
    edits = []
    for index, (first, second) in enumerate(zip(matches, matches[1:])):
        # Only adjacent words separated by plain spaces (no punctuation or line break).
        if not re.fullmatch(r"[^\S\n]+", text[first.end():second.start()]):
            continue
        left, right = normalize(first.group()), normalize(second.group())
        # Rule 1: subject-verb agreement.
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
        # Rule 2: a/an by the sound of the following word.
        if left in {"a", "an"} and (right in vocabulary or second.group().isupper()):
            if second.group().isupper() and len(second.group()) <= SPELLED_OUT_MAX and second.group() not in WORD_ACRONYMS:
                vowel_sound = second.group()[0] in VOWEL_INITIALS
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
        # Rule 3: plural after a quantifier, when the noun is in head position.
        upcoming = None
        if index + 2 < len(matches) and re.fullmatch(r"[^\S\n]+", text[second.end():matches[index + 2].start()]):
            upcoming = normalize(matches[index + 2].group())
        head_noun_position = (upcoming is None or upcoming in PLURAL_CONTEXT_WORDS
                              or upcoming.endswith("ed"))
        if (counts is not None and left in PLURAL_QUANTIFIERS and right.isalpha()
                and head_noun_position and not right.endswith("s")
                and counts.get(right + "s", 0) >= 5):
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
    """Run both correction orders on ``text``.

    Returns {"spell_then_grammar": (intermediate, final),
             "grammar_then_spell": (intermediate, final)}.
    Each component runs exactly once per order, and spelling applies only
    its preselected (confident) recommendations.
    """
    spelling = checker.correct(text)
    grammar = correct_grammar(text, checker.vocabulary, checker.counts)
    return {
        "spell_then_grammar": (spelling, correct_grammar(spelling, checker.vocabulary, checker.counts)),
        "grammar_then_spell": (grammar, checker.correct(grammar)),
    }
