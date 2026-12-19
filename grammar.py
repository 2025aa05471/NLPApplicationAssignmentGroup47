"""Three deliberately narrow grammar rules used in the correction-order experiment.\n\nRules: subject-verb agreement for personal pronouns, a/an selection by sound,\nand plural agreement after quantifiers such as "many" and "several".\n"""
import re

from checker import apply_edits, match_case, normalize, token_matches

AGREEMENT = {
    "i": {"are": "am", "is": "am", "has": "have", "does": "do"},
    "you": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "they": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
    "we": {"am": "are", "is": "are", "was": "were", "has": "have", "does": "do"},
}
for pronoun in ("he", "she", "it"):
    AGREEMENT[pronoun] = {"am": "is", "are": "is", "have": "has", "do": "does"}
VOWEL_SOUND = ("honest", "honor", "hour", "heir")
CONSONANT_SOUND = ("one", "once", "euro", "use", "usab", "usual", "uniform", "union", "unique", "unit", "univers", "ufo")
VOWEL_INITIALS = frozenset("AEFHILMNORSX")
OBJECT_CONTEXT = {"make", "makes", "made", "let", "lets", "help", "helps", "see", "watch"}
PLURAL_QUANTIFIERS = {"many", "several", "few", "both", "these", "those"}
SPELLED_OUT_MAX = 4
WORD_ACRONYMS = {"NASA", "NATO", "UNESCO", "ASCII", "SCUBA", "LASER", "RADAR"}
PLURAL_CONTEXT_WORDS = {"in", "on", "at", "of", "for", "from", "to", "last", "yesterday", "today",
                        "are", "were", "have", "had", "this", "that", "and", "before", "after"}


def correct_grammar(text, vocabulary, counts=None):
    matches = list(token_matches(text))
    edits = []
    for index, (first, second) in enumerate(zip(matches, matches[1:])):
        if not re.fullmatch(r"[^\S\n]+", text[first.end():second.start()]):
            continue
        left, right = normalize(first.group()), normalize(second.group())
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
    spelling = checker.correct(text)
    grammar = correct_grammar(text, checker.vocabulary, checker.counts)
    return {
        "spell_then_grammar": (spelling, correct_grammar(spelling, checker.vocabulary, checker.counts)),
        "grammar_then_spell": (grammar, checker.correct(grammar)),
    }
