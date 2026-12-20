# Technical Report

NLP Applications · Assignment 1 · Problem Statement 2 · Group 47

| Name | BITS ID |
|---|---|
| Wali Haider | 2025ab05295 |
| Agarwal Rankit Atulkumar | 2025ab05296 |
| Kavirayani Shankara Phanindra Sarma | 2025aa05471 |
| Maria Philomine Preethi L | 2025aa05900 |

The browser app handles spelling and wrong-word suggestions. The batch experiment compares the order of lightweight spelling and grammar corrections. See the [README](../README.md) in the submitted code for installation and reproduction commands.

## Where to find each requirement

| Requirement | Section |
|---|---|
| Task A: virtual lab, web interface, reproducible commands | [Virtual lab evidence](#virtual-lab-evidence) and the repository README |
| Task A: candidate generation, ranking, abstention, justification of parameters | [Method](#method) |
| Task A: dataset, baseline comparison, metric definitions | [Task A evaluation](#task-a-evaluation) |
| Task A: at least three failure cases | [Failure analysis](#failure-analysis) |
| Task B: dataset, limitations of the Task A checker | [Task B experiment](#task-b-experiment) and [Limitations of the Task A checker](#limitations-of-the-task-a-checker-on-the-grammar-set) |
| Task B: strategy comparison and the five analysis questions | [Answers to the analysis questions](#answers-to-the-analysis-questions) |
| Task B: existing products | [Existing writing tools](#existing-writing-tools) |
| Task B: architecture, design questions, approach comparison, diagram | [Proposed integrated architecture](#proposed-integrated-architecture) |

## Method

`checker.py` preserves character offsets and keeps punctuation, casing, and whitespace when applying word replacements. The candidate generator tests deletions, insertions, substitutions, and adjacent transpositions against a dictionary derived from the Brown Corpus and a manually curated supplement of modern terms. When no one-edit word exists, a fallback searches two-edit words and same-sound words. Same-sound words share a Soundex code and differ in length by at most one letter. The fallback runs only for words of 5–12 letters and at most 10 times per request, which bounds the worst case to about 1.3 s for 20 unknown long words. A short list of word groups such as `their/there/they're` adds candidates for contextual errors that pass dictionary lookup. A bundled list protects capitalized given names, including at the start of sentences. The app also protects glossary entries, recognized abbreviations, URLs, email addresses, and numbered identifiers. An unknown all-caps word of four or more letters can be considered for correction. The recommended replacement keeps the capitalization.

The baseline flags unknown words after the same preprocessing and protections. It picks the most frequent one-edit candidate and leaves the word unchanged when no candidate exists. The contextual approach ranks one-edit candidates, fallback candidates and curated confusion candidates by word frequency and immediate neighbors.

```text
score(candidate) = 0.45 × ln(1 + frequency)
                 + Σ ln(1 + 300 × bigram count / (unigram count + 30))
                 + 6.0 if a neighboring pair appears in the phrase list
                 + 3.0 for "plane" when the sentence has an air-travel cue (see below)
```

The sum considers the left and right bigrams within the current sentence. Dividing bigram counts by smoothed unigram counts favors characteristic combinations and limits spikes for rare words. The frequency term uses the observed count when available and a fixed prior of 16 for modern words missing from the corpus. The air-travel cue is a hand-written heuristic for the pair plane/plain, because Brown has too few travel sentences for bigram evidence to separate them. It requires two signals. An air-travel word (for example “pilot,” “flight,” “airport,” “gate”) must appear anywhere in the same sentence. A boarding or exit verb (for example “boarded,” “entered,” “left,” “flew”) must appear up to three words before the noun. Neither signal alone triggers it.

The cue was first written for one sentence, “The pilot left the plain at noon.” To test whether it generalizes, we widened the rule (air-travel word before or after the noun, a short window for the verb, a few more cue words) and wrote new sentences afterwards. With the cue on, 4 of 4 new air-travel sentences (“We entered the plain at the airport,” “The pilot flew the plain to Denver,” and two more) are corrected to “plane,” and 3 of 3 new non-air-travel controls stay unchanged (“Cattle grazed on the plain near the airport,” “The farmers left the plain after the harvest,” and “The pilot looked across the plain at dawn”). With the cue off, the same 4 sentences stay uncorrected. On the main evaluation sets the cue accounts for one case: without it the contextual checker corrects 29 of 35 errors (82.86%) instead of 30 (85.71%) and reaches 86.96% sentence correctness instead of 89.13%. The cue is therefore a small, disclosed addition and the headline numbers do not depend on it. It covers one confusion pair only. Other pairs, such as sow/sew, have no equivalent cue (see S40). A contextual alert requires a score gain of 1.65 and a context-only gain of 1.65 over the original. Preselection requires supporting evidence and a lead of at least 0.65 over the runner-up. Comparable contextual support for competing words, such as “cake” and “car,” leaves the choice to the user. Suggestions for unknown capitals require stronger evidence. The thresholds are heuristic, and the next two subsections show what happens when each one moves. Scores indicate relative ranking within one issue. Each suggestion card states the winning score, its margin over the runner-up, the corpus count and the context evidence, so the user can see why a word was preselected or kept.

### How lexical similarity is handled

Lexical similarity is a filter, not a score. Every dictionary word within one edit (insertion, deletion, substitution or adjacent transposition) is a candidate, and all of them start equal. Ranking among them uses corpus frequency and neighbor evidence only. The Soundex fallback adds two-edit words and same-sound words when no one-edit word exists, and it is the only place where pronunciation matters. This choice keeps the ranking explainable and avoids a fitted edit-cost model that the small dataset could not support. It has a cost. Edit costs are not weighted, so a likely keyboard slip and an unlikely one rank the same, and a correct word that is two edits away is missed unless the fallback applies. “Cancelled” is found for “cancalled” but “canceled” is not (S18), and “appl” goes to “apply,” which is more frequent than “apple” (G18).

### Parameter justification

Three values control how cautious the checker is. We swept each one on its own while the others stayed at their chosen value, and recorded the contextual checker's results on both datasets. The columns show detection precision (P), detection recall (R), labelled errors corrected (of 35), clean tokens changed (of 266), sentences correct on the spelling set (of 46) and sentences correct on the grammar set after spelling then grammar (of 34).

**Frequency weight (0.45).** This weight scales ln(1 + frequency) against the context evidence. It decides whether a common word can outvote a neighbor-supported one.

| Value | P | R | Corrected | Clean changed | Spelling sentences | Grammar sentences |
|---:|---:|---:|---:|---:|---:|---:|
| 0.00 | 97.06% | 94.29% | 27 | 0 | 38 | 27 |
| 0.20 | 97.06% | 94.29% | 28 | 0 | 39 | 26 |
| 0.30 | 97.06% | 94.29% | 29 | 0 | 40 | 26 |
| **0.45** | 97.06% | 94.29% | **30** | 0 | **41** | 26 |
| 0.60 | 96.97% | 91.43% | 29 | 0 | 40 | 26 |
| 1.00 | 96.97% | 91.43% | 29 | 0 | 40 | 26 |

With no frequency term the checker loses 3 corrections, because it cannot prefer a common word when the neighbors give no evidence. With a weight of 0.6 or more, frequent words outvote the context and recall drops. Only 0.45 gives the best result among the values tried, so this value is the most sensitive of the three. We chose it as the best of a coarse sweep. Its neighbors lose one case each.

**Context gain (1.65).** A real-word alternative must beat the written word by this much, in total score and in context evidence alone. It controls how readily a valid word is questioned.

| Value | P | R | Corrected | Clean changed | Spelling sentences | Grammar sentences |
|---:|---:|---:|---:|---:|---:|---:|
| 0.00 | 86.84% | 94.29% | 30 | 4 | 38 | 27 |
| 0.65 | 94.29% | 94.29% | 30 | 1 | 40 | 26 |
| 1.30 | 97.06% | 94.29% | 30 | 0 | 41 | 26 |
| **1.65** | 97.06% | 94.29% | 30 | 0 | 41 | 26 |
| 2.00 | 97.06% | 94.29% | 30 | 0 | 41 | 26 |
| 2.50 | 96.97% | 91.43% | 29 | 0 | 40 | 26 |

Values from 1.30 to 2.00 give identical results, so 1.65 sits inside a plateau and the exact number matters little. Below 1.0 the checker starts changing correct words (4 clean tokens at 0, a 1.5% false correction rate). Above 2.0 it starts missing real errors. We put the value in the middle of the safe range because a false alarm on a correct word costs more than a missed real-word error.

**Preselection margin (0.65).** The top candidate must lead the runner-up by this much to be preselected. Otherwise the original is kept and the user chooses.

| Value | P | R | Corrected | Clean changed | Spelling sentences | Grammar sentences |
|---:|---:|---:|---:|---:|---:|---:|
| 0.25 | 97.06% | 94.29% | 30 | 0 | 41 | 27 |
| 0.45 | 97.06% | 94.29% | 30 | 0 | 41 | 27 |
| **0.65** | 97.06% | 94.29% | 30 | 0 | 41 | 26 |
| 0.85 | 97.06% | 94.29% | 29 | 0 | 40 | 26 |
| 1.05 | 97.06% | 94.29% | 28 | 0 | 39 | 26 |
| 1.50 | 97.06% | 94.29% | 28 | 0 | 39 | 26 |

Detection does not depend on the margin, because it only decides whether a flagged word is preselected. Raising it to 0.85 or more loses one or two corrections. Lowering it to 0.45 gains one grammar-set sentence (G15, “ar,” where “are” leads “as” by 0.50). We still use 0.65. A margin between 0.45 and 0.65 fixes one case here, but this set has no case showing what an overconfident preselection costs on unseen text, and an automatic wrong edit is worse than asking the user.

These sweeps use the same cases that were used to refine the checker, so they show how sensitive the results are, not how well the values would transfer to new text. The values were chosen by hand before this sweep and the sweep did not change them.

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

### Limitations of the Task A checker on the grammar set

The Task A checker (“Spelling only” in the results) produces the exact reference sentence for 16 of 34 cases and corrects 8 of 28 labelled errors. It changes none of the 193 unlabelled word tokens, and it leaves all 11 clean controls unchanged. The 18 sentences it gets wrong fall into four groups.

| Group | Cases | What the checker did | Why |
|---|---|---|---|
| Grammar error with valid words | G03, G04, G05, G06, G31 (agreement, article, plural) | Left the sentence unchanged. | Every word is in the dictionary and the checker only reconsiders words in its confusion list. It has no notion of agreement or articles. The grammar rules added below fix all five. |
| Grammar error outside the new rules | G07 preposition, G08 word form, G24 tense | Left the sentence unchanged. | “Arrived to” and “was believe” need syntactic or lexical knowledge. “Yesterday he walks” needs a time-adverb and tense rule. No rule covers these, so they remain unsolved. |
| Spelling fixed, grammar left broken | G09 “a urgent,” G10 “an uniform,” G14 “She have,” G30, G32 “Several student” | Repaired the typo only. | The corrected word is right, but the surrounding article, verb or noun number no longer fits it. This is the main finding: spelling repair alone passes the error on. |
| Wrong or missing spelling decision | G12 “Thye,” G15 “ar,” G16 “to warm,” G18 “appl,” G19 “cak” | G12, G15, G19: kept the original. G16: no flag. G18: chose “apply.” | G12: “Thye” is capitalized, so a candidate needs context evidence of 2 or more, and it has none (“The” would also be wrong). G15: “are” leads “as” by 0.50, below the 0.65 margin. G16: “was too” occurs 44 times and “was to” 199 times in Brown, so the gain stays below 1.65. G18: “apply” has 56 Brown occurrences and “apple” 9, and the neighbor “an” gives no evidence for either. G19: “car,” “cat,” “cap” and “cake” all have context support within 0.65, so the checker abstains by design. |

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

#### Answers to the analysis questions

| Question | Answer | Evidence |
|---|---|---|
| Does the order of correction change the final output? | Yes. | Spelling first gives 26 correct sentences and grammar first gives 22. The outputs differ in four cases: G09, G10, G14 and G32. |
| Does spelling correction introduce or propagate grammatical errors? | It propagates them, and in one case it creates one. | Spelling only leaves “a urgent,” “an uniform,” “She have” and “Several student.” In G18 it turns “an appl” into “an apply,” which is an invalid noun phrase. |
| Does grammar correction interfere with valid spelling candidates? | Not on this set. | In G30 the grammar edit runs first and the spelling choice stays the same, because the spelling score only looks at the immediate neighbors. In G12 the grammar rule cannot fire at all, because “Thye” is not a pronoun yet. |
| Can both strategies give grammatical but semantically different sentences? | Not in the automated runs. The risk exists. | G19 has three acceptable outputs (“cake,” “cap,” “car”). Both strategies abstain, so the user chooses in the app. |
| Does either strategy change originally correct sentences? | No. | 0 of 193 unlabelled tokens changed in every strategy. All 11 clean controls are unchanged, including “If I were you,” “an MBA,” “a NASA lab” and “few good options.” |

Where several corrections are valid (G19), the dataset lists every acceptable replacement and every acceptable full sentence. A strategy is correct if its output equals any listed sentence, so abstaining on an ambiguous word does not count as correct.

#### Case notes

Spelling repair exposed grammar cues. In G09 and G10 it made an unknown word recognizable to the article rule. In G14 it exposed an agreement error in the verb. The grammar-first run left those issues until after its only grammar pass. G32 repeats the G14 pattern for plural agreement. G30 is the one mixed case where the grammar-first pass edits the sentence before spelling. Both orders reach the same final sentence because the article and agreement edits do not touch the misspelled word. In G12 both orders retain “Thye,” so the agreement rule never sees the expected pronoun. In G18 both orders select “apply” for “appl,” creating an invalid noun phrase. Neither order produced two grammatical outputs with different meanings on this set. G19 illustrates that risk because “cake,” “cap,” and “car” give grammatical sentences with different meanings. The dataset accepts all three, and both pipelines leave the ambiguous edit for review. Both preserved the clean controls, including “If I were you.” The JSON records the intermediate and final sentence for every case.

In the seven original mixed cases (G09–G15), the grammar-first pass left the input unchanged. G30 adds a case where it does edit first. There the grammar edit did not change the spelling candidates, because the spelling score uses only the immediate neighbors “are” and “an,” and “receiving” wins with either neighbor. The set still cannot show a grammar edit that changes which spelling candidate wins.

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

*Figure A. Proposed integrated architecture. Text is preprocessed once, spelling and grammar analysis run on the protected text, and both feed one shared candidate list. Edit sets are ranked and conflicts are resolved together. High-confidence edits are applied, ambiguous ones go to the user, and a single validation pass produces the final text.*

### Design questions at a glance

| Design question | Proposed answer | Experimental basis |
|---|---|---|
| How to separate spelling errors, grammar errors and wrong-word usage? | A word absent from the dictionary is a spelling error. A valid word that fails an agreement or morphology check is a grammar error. A valid word that fits its neighbors worse than a close alternative is a contextual error. | S-cases for non-words and real words, G03 to G06 for grammar with valid words, G16 and G17 for contextual words. |
| How do POS tagging, morphology, dependency parsing or embeddings help? | POS and morphology tags replace the pronoun and quantifier lists. Dependency links connect a subject to its verb across other words. Contextual embeddings rank in-vocabulary alternatives beyond adjacent words. | The rules fail on G07, G08 and G24, and the bigram score misses G16 (“to warm”). |
| Which correction runs first? | Spelling first for unknown words, because an unknown word blocks the grammar rules. Overlapping proposals are scored together. | Spelling first is better by 4 sentences, and the difference comes from G09, G10, G14 and G32. |
| How are conflicts resolved? | Score the original, each single edit and a small set of compatible combinations. Keep the highest-scoring set. If the lead is small, ask the user. | G12 and G18 show a single early lexical choice hiding or breaking the intended syntax. |
| How is a meaning change detected? | Compare the content words, negation, numbers and named entities before and after, and re-parse the result. | G19: “cake,” “cap” and “car” are all grammatical and mean different things. |
| How are repeated corrections, propagation and extra edits avoided? | Run each component once, keep the original span and reason for every edit, validate once, and surface any new warning instead of rewriting. | Each strategy applies each component once. 0 of 193 clean tokens changed. |
| When is user confirmation requested? | When plausible candidates differ in meaning, when the margin is below the threshold, or when components disagree. | The 0.65 margin and the competing-meaning rule keep G19 and S20 unselected. |

### Comparing integration approaches

| Criterion | Sequential pipeline (spelling, then rules) | Joint contextual model |
|---|---|---|
| Correction accuracy and context | 67.86% correction accuracy and 76.47% sentence correctness on the 34-case set. Uses only adjacent words, so long-range agreement is missed. | Not measured here. Can use the whole sentence, so it should handle long-range agreement and ambiguous nouns better. |
| Complexity and response time | About 1.8 ms per sentence for both orders on a laptop CPU. The worst case is bounded by the fallback budget. | One encoder or sequence-to-sequence pass per sentence. Typically tens to hundreds of milliseconds on a CPU, and it needs more memory. |
| Annotated training data | Needs only corpus counts and hand-written rules. | Needs many paired erroneous and corrected sentences that cover spelling and grammar together. |
| Interpretability | Each edit has a rule or a score with its margin and evidence. | Edits come from model probabilities and are hard to explain. |
| Preserving meaning | Edits are single tokens and the original is kept when evidence is weak. | Can rewrite freely, so it needs a separate meaning check. |

The two-stage pipeline is inexpensive and explainable. Spelling first was the better default on these rules. It exposes cues for the grammar stage, but a wrong early lexical choice can hide the intended syntax. A joint contextual model could rank interacting edits in one pass, expanding the context beyond adjacent tokens. That approach needs more annotated spelling and grammar pairs, has higher inference costs, and is harder to trace.

A bounded candidate reranker combines useful properties of both. Use dictionary membership to identify non-words and a POS and morphology check to identify agreement errors. Dependency parsing links subjects to verbs even across intervening words. Flag an in-vocabulary word as contextual only when a second lexical candidate improves fit without introducing an unsupported grammatical change. Prefer spelling first for unknown words that block parsing. When proposals overlap or touch related tokens, score the original, each single edit, and a small set of compatible edit combinations. Bound the candidate count and cache document analysis during review to control latency. Start with rules and count-based ranking, then test a contextual encoder against a separately collected set before committing to its extra latency or training needs.

Compare the final parse with the original and protect names, quantities, units, negation, and glossary terms. A change to a content word that makes a sentence more fluent can still change its meaning. Ask for confirmation when plausible options point to different entities or actions, when the contextual margin is small, or when components disagree without strong evidence. Keep the reason and original span for each edit. Apply edits once and run one validation pass. If validation introduces new warnings, surface the result for review and avoid repeatedly rewriting the same span.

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

Figure 1. The test suite passes (26 tests when captured) and the evaluation prints the dictionary-baseline spelling metrics. Seven tests for the air-travel cue were added later. The final suite has 33 tests, and the evaluation results are unchanged.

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
