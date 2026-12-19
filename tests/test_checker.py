import pytest

from checker import SpellChecker, soundex
from grammar import compare_orders, correct_grammar


@pytest.fixture(scope="module")
def checker():
    return SpellChecker()


def grammar(checker, text):
    return correct_grammar(text, checker.vocabulary, checker.counts)


def test_non_word_is_corrected(checker):
    assert checker.correct("Please send the documnt before Friday.") == "Please send the document before Friday."


def test_transposition_is_corrected(checker):
    assert checker.correct("Please check the calender.") == "Please check the calendar."


def test_clean_sentence_is_unchanged(checker):
    text = "The Kubernetes cluster is running."
    assert checker.correct(text) == text


def test_glossary_term_is_preserved(checker):
    text = "We use Aconex daily."
    assert checker.analyze(text, glossary="Aconex") == []


def test_real_word_confusion_is_flagged(checker):
    issues = checker.analyze("The meal was to expensive.")
    assert [issue["original"] for issue in issues] == ["to"]


def test_original_kept_without_evidence(checker):
    issues = checker.analyze("They ordered the cak.")
    assert issues and issues[0]["recommended"] is None


def test_issue_reason_reports_score(checker):
    issue = checker.analyze("Please send the documnt.")[0]
    assert "scores" in issue["reason"]


def test_soundex_groups_similar_sounds():
    assert soundex("robert") == soundex("rupert")


def test_fallback_finds_two_edit_word(checker):
    assert "recommend" in checker.fallback_candidates("recsomend")


@pytest.mark.parametrize("text, expected", [
    ("She have a car.", "She has a car."),
    ("I is ready.", "I am ready."),
    ("She bought a umbrella.", "She bought an umbrella."),
    ("She bought an unit.", "She bought a unit."),
    ("I read several book last year.", "I read several books last year."),
])
def test_grammar_rules(checker, text, expected):
    assert grammar(checker, text) == expected


@pytest.mark.parametrize("text", [
    "Please make it do the work.",
    "She works at a NASA lab.",
    "If I were you, I would wait.",
    "Many people agree with these data.",
    "Few good options remain.",
])
def test_grammar_leaves_clean_sentences(checker, text):
    assert grammar(checker, text) == text


def test_order_changes_outcome(checker):
    outcome = compare_orders("Several studnet attended the lecture.", checker)
    assert outcome["spell_then_grammar"][1] == "Several students attended the lecture."
    assert outcome["grammar_then_spell"][1] == "Several student attended the lecture."
