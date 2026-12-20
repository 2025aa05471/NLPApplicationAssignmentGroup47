# Technical Report

NLP Applications · Assignment 1 · Problem Statement 2 · Group 47

| Name | BITS ID |
|---|---|
| Wali Haider | 2025ab05295 |
| Agarwal Rankit Atulkumar | 2025ab05296 |
| Kavirayani Shankara Phanindra Sarma | 2025aa05471 |
| Maria Philomine Preethi L | 2025aa05900 |

Code repository: https://github.com/2025aa05471/NLPApplicationAssignmentGroup47

The browser app handles spelling and wrong-word suggestions. The batch experiment compares the order of lightweight spelling and grammar corrections. See the [repository README](../README.md) for installation and reproduction commands.

## Method

`checker.py` preserves character offsets and keeps punctuation, casing, and whitespace when applying word replacements. The candidate generator tests deletions, insertions, substitutions, and adjacent transpositions against a dictionary derived from the Brown Corpus and a manually curated supplement of modern terms. When no one-edit word exists, a fallback searches two-edit words and same-sound words. Same-sound words share a Soundex code and differ in length by at most one letter. The fallback runs only for words of 5–12 letters and at most 10 times per request, which bounds the worst case to about 1.3 s for 20 unknown long words. A short list of word groups such as `their/there/they're` adds candidates for contextual errors that pass dictionary lookup. A bundled list protects capitalized given names, including at the start of sentences. The app also protects glossary entries, recognized abbreviations, URLs, email addresses, and numbered identifiers. An unknown all-caps word of four or more letters can be considered for correction. The recommended replacement keeps the capitalization.

The baseline flags unknown words after the same preprocessing and protections. It picks the most frequent one-edit candidate and leaves the word unchanged when no candidate exists. The contextual approach ranks one-edit candidates, fallback candidates and curated confusion candidates by word frequency and immediate neighbors.

```text
score(candidate) = 0.45 × ln(1 + frequency)
                 + Σ ln(1 + 300 × bigram count / (unigram count + 30))
                 + 6.0 if a neighboring pair appears in the phrase list
                 + 3.0 for the plane candidate in a boarding or exit context
```

The sum considers the left and right bigrams within the current sentence. Dividing bigram counts by smoothed unigram counts favors characteristic combinations and limits spikes for rare words. The frequency term uses the observed count when available and a fixed prior of 16 for modern words missing from the corpus. The aviation cue combines a nearby action such as “boarded” or “left” with an aviation term such as “pilot.” A contextual alert requires a score gain of 1.65 and a context-only gain of 1.65 over the original. Preselection requires supporting evidence and a lead of at least 0.65 over the runner-up. Comparable contextual support for competing words, such as “cake” and “car,” leaves the choice to the user. Suggestions for unknown capitals require stronger evidence. Scores indicate relative ranking within one issue. Each suggestion card states the winning score, its margin over the runner-up, the corpus count and the context evidence, so the user can see why a word was preselected or kept.

Lexical similarity enters through the candidate tiers rather than as a term in the score. One-edit words are always tried first, and two-edit and same-sound words are searched only when no one-edit word exists. A closer word therefore never competes with a more distant one, and the score only has to choose among words that are equally close to the typo.

### Ranking parameters and sensitivity

The thresholds were set by hand on the development cases, so we checked how much the results depend on each one. The table moves one parameter at a time and reruns `evaluate.py` on the full 46-case spelling set. Every other setting stays as shipped.

| Parameter (shipped value) | Changed to | Contextual checker result | What changed |
|---|---|---|---|
| None (as shipped) | | F1 95.65%, 30/35 corrected, 0/266 clean changed | |
| Context gain for real-word alerts (1.65) | 1.0 or 1.25 | F1 94.29%, 30/35, **1/266 clean changed** | Clean control S39 “looked across the plain” becomes “plane.” |
| | 2.0 | Same as shipped | |
| | 2.5 | F1 94.12%, 29/35 | S10 “break pads” is no longer corrected to “brake.” |
| Preselection margin (0.65) | 0.3 | Same spelling result. In Task B, G15 “We ar” is now preselected as “are.” | |
| | 1.0 / 1.5 | 29/35 / 28/35 corrected | Correct wins with a smaller lead fall back to “Keep original”: S27 “uplaod” at 1.0, plus S21 “coty” at 1.5. |
| Frequency weight (0.45) | 0.25 | 28/35 corrected | With frequency weighted down, S21 “coty” and S27 “uplaod” no longer reach preselection. |
| | 0.7 / 1.0 | F1 94.12%, 29/35 | Frequency outweighs context: S10 keeps “break.” |
| Aviation cue (+3.0) | 0 | F1 94.12%, 29/35 | S15 “The pilot left the plain” is no longer corrected. |

The context-gain threshold of 1.65 is the lowest value that leaves the clean control S39 alone. Values from 1.65 to 2.0 give identical results. The preselection margin sits in a flat region: 0.3 to 0.65 give the same spelling result, and we kept the more conservative end because an unnecessary edit costs the user more than an extra click. The frequency weight of 0.45 is the only value we tested that keeps both the frequency-driven cases (S21, S27) and the context-driven case S10 correct.

The aviation cue is a narrow, case-specific rule, and we report it as such. It was added for S15, where the deciding word “pilot” is three words away and outside the one-word bigram window. It fires only for *plain/plane* after a determiner, with a boarding or leaving verb just before and an aviation word earlier in the same sentence. The clean control S39 checks that it does not fire on “across the plain.” Removing it costs exactly one case (S15). We kept it as a stand-in for the sentence-level topic context that the bigram model lacks. The proposed architecture below replaces it with general sentence-level context.

All of these runs use the same cases the thresholds were chosen on. They show how stable the results are around the chosen values, not how the checker performs on unseen text. S43–S46 were not used for tuning, and they are the better guide to unseen text.

The vocabulary and phrase list are inspectable in [data](../data/). To recreate the counts, download [the Brown archive](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/brown.zip) and run `python build_model.py /path/to/brown.zip`. The builder preserves unigrams and includes word pairs seen at least twice. See the [corpus redistribution notice](../data/BROWN-README.txt).

## Task A evaluation

The [spelling dataset](../evaluation/spelling_cases.json) contains 46 cases and 35 labelled error tokens. Cases include typos, real-word confusion, several errors in one sentence, ambiguous corrections, clean sentences, names, and domain terms. Each label identifies an original token and the acceptable replacements. S35–S42 were added after browser testing. S43–S46 were added after the fallback search was written and were not used to tune thresholds. The other cases include examples used to refine the checker, so the figures are optimistic for unseen text.

| Metric | Dictionary baseline | Contextual checker |
|---|---:|---:|
| Detection precision | 96.15% (25/26) | 97.06% (33/34) |
| Detection recall | 71.43% (25/35) | 94.29% (33/35) |
| Detection F1 | 81.97% | 95.65% |
| Correction accuracy | 65.71% (23/35) | 85.71% (30/35) |
| False correction rate | 0.38% (1/266) | 0.00% (0/266) |
| Sentence-level correctness | 71.74% (33/46) | 89.13% (41/46) |

Evaluation aligns each token with its original position. A flagged labelled token is a true positive even when the checker abstains or ranks the wrong replacement. A flag on a clean token is a false positive. A missed labelled token is a false negative. Precision is TP/(TP+FP), recall is TP/(TP+FN), and F1 is 2TP/(2TP+FP+FN). Correction accuracy is the number of labelled tokens replaced with any acceptable answer divided by all labelled error tokens. False correction rate counts unlabelled tokens actually changed, divided by all unlabelled word tokens. Sentence-level correctness in Task B requires an exact match to any complete reference sentence, including the untouched original for a clean case.

The case set is small and covers selected problem types. It measures performance on the included cases. Both methods share a dictionary, so vocabulary gaps can affect either method. A later local browser test also missed “to heavy.” Real-word coverage depends on the available context evidence.

### Failure analysis

| Case | Observed result | Why it failed |
|---|---|---|
| S18 · “cancalled” | The checker lists “cancelled” and keeps the original by default. | “Cancelled” has sparse corpus evidence and no matching neighbor pairs. “Canceled” lies outside the one-edit search. |
| S20 · “ordered the cak” | The checker offers alternatives and defaults to “Keep original.” | The sentence provides weak evidence for choosing a specific object. The scoring rule counts this abstention as an uncorrected error. |
| S40 · “sow a button” | Both methods miss the error. | “Sow” is in the dictionary, and “sow/sew” is outside the supported confusion list. |
| S43 · “NASA” | The baseline changes it to “NARA.” The checker flags it but keeps the original. | “NASA” is missing from the vocabulary, and four-letter capitals are eligible for correction. The checker's stronger evidence rule for capitals prevents the edit but still raises a false alarm. |
| S45 · “deployement” | The checker lists “deployment” and keeps the original. | “Deployment” occurs once in the Brown Corpus, so frequency and context evidence stay below the preselection threshold. |
| S46 · “meet you hear” | Both methods miss the error. | “Hear/here” is in the confusion list. “Here at” occurs 10 times in the corpus, but “you hear” occurs 11 times against 7 for “you here,” so the context gain for “here” stays below the 1.65 threshold. |

The [virtual-lab evidence](#virtual-lab-evidence) shows S18 and S40 in the browser (Figures 8 and 9).

## Task B experiment

The [grammar dataset](../evaluation/grammar_cases.json) has 34 sentences and 28 annotated errors. It covers spelling only, grammar only, mixed errors, contextual errors, ambiguous targets, and clean inputs. Its grammar labels include subject–verb agreement, indefinite articles, prepositions, word form, and tense. The clean controls include subjunctive “I were,” an initialism preceded by “an,” an object pronoun (“make it do”), an acronym read as a word (“a NASA lab”) and quantifiers before correct plurals. G28–G34 were added to test the new rules and the false positives found in review.

### Limitations of the Task A checker on this set

We first ran the unchanged Task A checker (“Spelling only” below) on all 34 sentences. It corrected 8 of 28 labelled errors and produced 16 fully correct sentences. It changed no clean word. The failures fall into four groups, and each one comes from how the checker is built.

| Limitation | Cases | Why |
|---|---|---|
| Grammar errors made of valid words are invisible | G03 “They is,” G04 “She have,” G05 “a hour,” G06 “an new,” G07 “arrived to,” G08 “was believe,” G24 “Yesterday he walks,” G31 “several book” | Detection is dictionary lookup plus a fixed confusion list. Every word here is a valid word outside that list. The bigram score rates candidates for a flagged word but never asks whether the sentence structure is right. |
| A correct spelling fix leaves or creates a grammar error | G14 “She hvae” → “She have,” G10 “an unniform” → “an uniform,” G09 “a urgnt” → “a urgent,” G32 “Several studnet” → “Several student,” G30 | The checker repairs the word in isolation. In G14 the repair introduces a new agreement error. In the other cases a grammar error that was hidden behind the typo becomes visible but stays unfixed. |
| Wrong word class chosen | G18 “an appl” → “an apply” | Frequency and neighbor counts favor “apply.” Without part-of-speech information the checker cannot see that a noun is needed after “an.” |
| Abstentions and real-word misses | G12 “Thye,” G15 “We ar,” G16 “to warm,” G19 “a cak” | “Thye” is capitalized, so it needs context evidence in case it is a name. “ar” has several close candidates and the lead of “are” is below the 0.65 margin. For “to warm,” the context gain for “too” stays below 1.65. G19 is genuinely ambiguous, and abstaining there is the intended behavior. |

These limitations motivated the grammar component. Its three rules target the first two groups, which are the largest.

The experimental component in `grammar.py` implements three rules.

- **Subject–verb agreement.** It corrects a personal pronoun followed by a form of *be*, *have* or *do*. The rule skips the pronoun when the previous word is a causative or perception verb such as *make*, *let* or *see*, because “make it do” takes a bare infinitive. It also skips coordinated subjects such as “he and I.”
- **Indefinite articles.** It corrects *a/an* before recognized words, with pronunciation exceptions for words such as *hour* and *uniform*. Capitals of up to four letters are read letter by letter (“an MBA”). Acronyms read as words, such as NASA and UNESCO, follow their first letter.
- **Plural agreement after quantifiers.** After *many*, *several*, *few*, *both*, *these* or *those*, it pluralizes a singular noun when the plural occurs at least five times in the corpus. The rule fires only when the noun is followed by a sentence end, a preposition, a time word, an auxiliary or a past-tense verb. This keeps “few good options” unchanged.

Prepositions, word form, and tense remain diagnostic cases for the evaluation. Both orders use the same two components and each component runs once. Automated batch results use only preselected spelling replacements.

| Strategy | Correction accuracy | False correction rate | Sentence-level correctness |
|---|---:|---:|---:|
| Spelling only | 28.57% (8/28) | 0.00% (0/193) | 47.06% (16/34) |
| Spelling → grammar | 67.86% (19/28) | 0.00% (0/193) | 76.47% (26/34) |
| Grammar → spelling | 53.57% (15/28) | 0.00% (0/193) | 64.71% (22/34) |

| Case | Spelling → grammar | Grammar → spelling |
|---|---|---|
| G09 · “a urgnt message” | “a urgent message” → “an urgent message” | “a urgnt message” → “a urgent message” |
| G10 · “an unniform” | “an uniform” → “a uniform” | “an unniform” → “an uniform” |
| G14 · “She hvae” | “She have” → “She has” | “She hvae” → “She have” |
| G32 · “Several studnet attended” | “Several student” → “Several students” | “Several studnet” → “Several student” |
| G30 · “They is recieving a invitation” | “They is receiving a invitation” → “They are receiving an invitation” | “They are recieving an invitation” → “They are receiving an invitation” |

Spelling repair exposed grammar cues. In G09 and G10 it made an unknown word recognizable to the article rule. In G14 it exposed an agreement error in the verb. The grammar-first run left those issues until after its only grammar pass. G32 repeats the G14 pattern for plural agreement. G30 is the one mixed case where the grammar-first pass edits the sentence before spelling. Both orders reach the same final sentence because the article and agreement edits do not touch the misspelled word. In G12 both orders retain “Thye,” so the agreement rule never sees the expected pronoun. In G18 both orders select “apply” for “appl,” creating an invalid noun phrase. Neither order produced two grammatical outputs with different meanings on this set. G19 illustrates that risk because “cake,” “cap,” and “car” give grammatical sentences with different meanings. The dataset accepts all three, and both pipelines leave the ambiguous edit for review. Both preserved the clean controls, including “If I were you.” The JSON records the intermediate and final sentence for every case.

In the seven original mixed cases (G09–G15), the grammar-first pass left the input unchanged. G30 adds a case where it does edit first. There the grammar edit did not change the spelling candidates, because the spelling score uses only the immediate neighbors “are” and “an,” and “receiving” wins with either neighbor. The set still cannot show a grammar edit that changes which spelling candidate wins.

### Answers to the analysis questions

| Question | Answer | Evidence |
|---|---|---|
| Does the order of correction influence the final output? | Yes. Spelling first gives 26/34 fully correct sentences against 22/34 for grammar first, with the same false correction rate (0/193). | G09, G10, G14 and G32 end differently. In each case the grammar rules cannot act on a misspelled word, so grammar first misses its only chance. |
| Does spelling correction introduce or propagate grammatical errors? | Yes, in both ways. | Introduce: G14 “hvae” → “have” creates “She have,” which only spelling first then repairs. Propagate: G10 “an uniform” and G09 “a urgent” leave a now-visible article error. G18 “appl” → “apply” creates an invalid noun phrase that no rule repairs. |
| Does grammar correction interfere with valid spelling candidates? | Not observed on this set. | G30 is the only case where grammar edits first (“They are … an invitation”). “Receiving” wins with either neighbor, because the spelling score uses only adjacent words. Grammar first does hurt indirectly, by spending its single pass before the typos are fixed. |
| Do the strategies produce grammatical but semantically different sentences? | Not between the two strategies here. The risk is real, though. | In G19 “a cak,” “cake,” “cap” and “car” all give grammatical sentences with different meanings. Both strategies abstain and leave the choice to the user. |
| Does either strategy unnecessarily modify correct sentences? | No. | 0 of 193 clean tokens changed in either order. Both preserve every clean control: “If I were you,” “make it do,” “a NASA lab,” “an MBA,” and “few good options.” |

**Multiple valid corrections.** Each labelled edit lists every acceptable replacement, and each case lists every acceptable complete sentence. For example, G19 accepts “cake,” “cap” and “car,” and spellings such as “cancelled/canceled” are both accepted. An edit counts as corrected when it matches any acceptable word. A sentence counts as correct when it matches any acceptable sentence. When the checker abstains on an ambiguous word, that word counts as uncorrected. This is why G19 lowers both strategies’ scores even though abstaining is the intended behavior.

### Existing writing tools

The same eight original sentences were tested independently in **Harper CLI 3.4.0** and **macOS 26.7.1 Spelling and Grammar**. The macOS run used the public AppKit proofreading interface associated with system spelling and grammar checks. Neither tool was given our gold labels or a pre-corrected sentence. The comparison concerns the first set of diagnostics and suggestions. Interactive rewriting, Apple Intelligence, and other editions were outside this test.

| Case | Harper | macOS Spelling and Grammar |
|---|---|---|
| G03 · pronoun agreement | Suggested “are.” | Offered “am” and “are” for the agreement warning. |
| G07 · preposition | Suggested “at” and “in.” | No diagnostic. |
| G09 · interacting article and typo | Flagged both and included “an” and “urgent.” | Detected the typo and offered “urgent.” |
| G10 · interacting article and typo | Suggested “uniform,” leaving the article warning absent. | Suggested “uniform,” leaving the article warning absent. |
| G14 · interacting verb typo and agreement | Listed “have” before the reference “has.” | Suggested “have” and separately flagged a possible sentence fragment. |
| G16 · “to warm” | No diagnostic. | No diagnostic. |
| G19 · ambiguous spelling | Preferred “cat,” with “cake” and “car” among alternatives. | Preferred “cal,” with “car” among the first five alternatives. |
| G21 · clean “a university” | No diagnostic. | No diagnostic. |

See [raw product results](../evaluation/product_results.json). On macOS with Swift and the [Harper CLI](https://github.com/Automattic/harper/releases/tag/v3.4.0), regenerate them with these commands.

```bash
swiftc evaluation/apple_proofreading.swift -o /tmp/assignment-apple-proofreading
python compare_products.py --harper /path/to/harper-cli --apple /tmp/assignment-apple-proofreading
```

## Proposed integrated architecture

```mermaid
flowchart TD
    A["Input text"] --> B["Preprocess text and protect names and terms"]
    B --> C["Detect non-word and contextual spelling errors"]
    B --> D["Analyze grammar with POS, morphology and dependency parsing"]
    C --> E["Generate spelling and grammar candidates with original option"]
    D --> E
    E --> F["Rank compatible edit sets using context and grammar"]
    F --> G["Resolve conflicts and check for meaning changes"]
    G --> H["Apply high-confidence edits"]
    G --> I["Request user confirmation for ambiguous edits"]
    H --> J["Validate once and present final text"]
    I --> J
```

*Architecture diagram. Proposed workflow: preprocessing, spelling-error detection and grammatical analysis run in parallel, then feed shared candidate generation, contextual ranking, conflict resolution and the final correction step.*

| Criterion | Sequential pipeline (spelling, then rules) | Joint contextual model |
|---|---|---|
| Correction accuracy and context | 67.86% correction accuracy and 76.47% sentence correctness on the 34-case set. Uses only adjacent words, so long-range agreement is missed. | Not measured here. Can use the whole sentence, so it should handle long-range agreement and ambiguous nouns better. |
| Complexity and response time | About 1.8 ms per sentence for both orders on a laptop CPU. The worst case is bounded by the fallback budget. | One encoder or sequence-to-sequence pass per sentence. Typically tens to hundreds of milliseconds on a CPU, and it needs more memory. |
| Annotated training data | Needs only corpus counts and hand-written rules. | Needs many paired erroneous and corrected sentences that cover spelling and grammar together. |
| Interpretability | Each edit has a rule or a score with its margin and evidence. | Edits come from model probabilities and are hard to explain. |
| Preserving meaning | Edits are single tokens and the original is kept when evidence is weak. | Can rewrite freely, so it needs a separate meaning check. |

The two-stage pipeline is inexpensive and explainable. Spelling first was the better default on these rules. It exposes cues for the grammar stage, but a wrong early lexical choice can hide the intended syntax. A joint contextual model could rank interacting edits in one pass, expanding the context beyond adjacent tokens. That approach needs more annotated spelling and grammar pairs, has higher inference costs, and is harder to trace.

A bounded candidate reranker combines useful properties of both. Use dictionary membership to identify non-words and a POS and morphology check to identify agreement errors. Dependency parsing links subjects to verbs even across intervening words. Flag an in-vocabulary word as contextual only when a second lexical candidate improves fit without introducing an unsupported grammatical change. Prefer spelling first for unknown words that block parsing. When proposals overlap or touch related tokens, score the original, each single edit, and a small set of compatible edit combinations. Bound the candidate count and cache document analysis during review to control latency. Start with rules and count-based ranking, then test a contextual encoder against a separately collected set before committing to its extra latency or training needs.

### How the design answers the seven challenges

| Challenge | Proposed handling | Experimental basis |
|---|---|---|
| 1. Telling spelling errors, grammatical errors and wrong-word usage apart | An out-of-vocabulary word is a spelling error. A valid word that fails a POS or morphology check against its subject or determiner is a grammatical error. A valid word that passes those checks but has a confusable alternative with much better contextual fit is wrong-word usage. | The Task A checker saw none of the eight pure-grammar cases (G03–G08, G24, G31), because every word was valid. Confusion sets caught S-set real-word errors but missed G16 “to warm.” |
| 2. How POS tagging, morphology, dependency parsing and contextual embeddings help | POS tags rule out wrong word classes (G18 “an apply”). Morphology generates the right inflection (have → has, student → students). Dependency parsing links a subject to its verb across intervening words, which adjacent-word rules cannot do. Contextual embeddings score candidates against the whole sentence instead of one neighbor on each side. | G18 failed for lack of POS. The agreement rule only works when the pronoun is next to the verb. S15 needed a hand-written aviation cue because “pilot” was outside the bigram window. S46 “meet you hear” failed because one-word context favored “hear.” |
| 3. Which correction goes first | Fix unknown words first when they block analysis, then run grammar. Better still, score the compatible combinations jointly so that order stops mattering. | Spelling first beat grammar first (26 vs 22 of 34 sentences). Every difference came from a typo hiding a grammar cue (G09, G10, G14, G32). |
| 4. Resolving conflicting recommendations | When the two components propose edits to the same or related tokens, score the original, each single edit, and each compatible pair together, and keep the best-supported set. If no set clearly wins, ask the user. | G14: spelling proposes “have” and grammar then needs “has.” Only a joint view sees that “has” is the intended end state. |
| 5. Detecting meaning-changing edits | Protect names, numbers, units, negation and glossary terms. Compare the content words and the parse before and after editing. Flag an edit when the top alternatives name different entities or actions. | G19 “a cak”: cake, cap and car are all grammatical but mean different things. The competing-meaning check correctly abstained. |
| 6. Preventing repeated corrections, propagation and unnecessary edits | Each component edits a span at most once. A single validation pass follows. If validation raises new warnings, the result goes to review instead of another automatic rewrite. Keep the original as a candidate at every stage. | Each component ran once per order, and neither order changed any of the 193 clean tokens. Lowering the context gain to 1.25 caused the first unnecessary edit (S39), which shows that the margin is what prevents over-correction. |
| 7. When to ask the user | Ask when the winning margin is small, when plausible candidates differ in meaning, when an unknown capitalized word might be a name, or when the components disagree without strong evidence. | S18, S20, S45, G12 and G19 all defaulted to “Keep original,” and none of them was a wrong edit. |

## Virtual lab evidence

The web interface and batch evaluation were run on a Linux VM in BITS Prayogshala. The browser connected to Flask at `http://127.0.0.1:5183` inside the VM. The screenshots below were captured in the lab with the final code. The metrics printed in the lab match the tables above and the committed `evaluation/results.json`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m flask --app app run --host 127.0.0.1 --port 5183
# In a second terminal, run the evaluation.
.venv/bin/python -m pytest
.venv/bin/python evaluate.py
```

![Tests and baseline metrics](../screenshots/lab-01-tests-and-spelling-metrics.png)

Figure 1. The test suite passes (26 tests) and the evaluation prints the dictionary-baseline spelling metrics.

![Contextual checker metrics](../screenshots/lab-02-contextual-metrics.png)

Figure 2. Contextual checker metrics: 30 of 35 errors corrected, detection F1 0.9565, no clean tokens changed. The grammar section begins with the spelling-only run.

![Grammar order metrics](../screenshots/lab-03-grammar-order-metrics.png)

Figure 3. Grammar experiment: spelling first reaches 0.7647 sentence correctness and grammar first reaches 0.6471. Neither strategy changes a clean token.

![App home page](../screenshots/lab-04-app-home.png)

Figure 4. The Flask app running at 127.0.0.1:5183 inside the lab VM.

![Ranked suggestions](../screenshots/lab-05-ranked-suggestions.png)

Figure 5. After Check text, the app highlights “chek,” “to” and “conection.” Each card shows the score, the margin over the runner-up, the corpus count and the context evidence.

![Corrected text](../screenshots/lab-06-corrected-text.png)

Figure 6. After Apply selected changes, the corrected passage fixes all three errors and keeps “Kubernetes.”

![Terminal output](../screenshots/lab-07-terminal-output.png)

Figure 7. The Flask terminal prints the original and corrected text for each applied request.

![Failure case review](../screenshots/lab-08-failure-review.png)

Figure 8. Failure case: “meting” gets a confident suggestion, “cancalled” defaults to Keep original because the evidence is weak, and “sow” is not flagged.

![Failure case result](../screenshots/lab-09-failure-result.png)

Figure 9. After applying, “cancalled” and the real-word error “sow” remain in the output.

![Order comparison with different outcomes](../screenshots/lab-10-order-comparison-differs.png)

Figure 10. Order comparison where the outcome differs. Spelling first exposes “student” and “have” to the grammar rules and gives “Several students … She has.” Grammar first sees only misspellings and leaves “Several student … She have.”

![Order comparison with the same outcome](../screenshots/lab-11-order-comparison-same.png)

Figure 11. Order comparison where grammar first edits before spelling. Both strategies reach “They are receiving an invitation.”

## References

- [Brown Corpus in the NLTK Book](https://www.nltk.org/book/ch02.html#brown-corpus) describes the corpus used for the bundled word and bigram counts.
- [Flask documentation](https://flask.palletsprojects.com/en/stable/) covers the HTTP server, templating, and local development workflow.
- [Peter Norvig’s spelling corrector](https://www.norvig.com/spell-correct.html) explains one-edit candidate generation and frequency ranking.
- [Harper CLI 3.4.0](https://github.com/Automattic/harper/releases/tag/v3.4.0) provides one external comparison.
- [Apple NSSpellChecker documentation](https://developer.apple.com/documentation/appkit/nsspellchecker) describes the macOS spelling and grammar checks used for the other comparison.
