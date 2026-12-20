// Front end for the spell checker. Talks to the Flask endpoints /api/check, /api/apply and /api/compare.

// Page elements.
const form = document.querySelector("#checker");
const textInput = document.querySelector("#text");
const glossary = document.querySelector("#glossary");
const review = document.querySelector("#review");
const original = document.querySelector("#original");
const corrected = document.querySelector("#corrected");
const cards = document.querySelector("#issues");
const status = document.querySelector("#status");
const checkButton = document.querySelector("#check");
const applyButton = document.querySelector("#apply");
const compareButton = document.querySelector("#compare");
const strategies = document.querySelector("#strategies");
// revision increases on every edit or new check. A response that arrives for an older revision is
// dropped, so a slow request can never overwrite newer text.
let revision = 0;
// The text and glossary that were last checked. Apply and compare always use these, not the live textarea.
let reviewed = null;

/** Show a status or error message under the form. */
function setStatus(message, error = false) {
  status.textContent = message;
  status.dataset.error = error;
}

/** Hide results when the input changes, because they no longer match the text. */
function resetReview() {
  revision += 1;
  reviewed = null;
  review.hidden = true;
  strategies.hidden = true;
  setStatus("");
}

/** POST JSON and return the parsed reply. Throws with the server's message on an HTTP error. */
async function post(path, data) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Something went wrong.");
  return result;
}

/** Render the original text with each suspect word wrapped in a clickable <mark>. */
function drawOriginal(text, issues) {
  // Array.from splits by code point, matching the character offsets that Python returns.
  const characters = Array.from(text);
  let end = 0;
  original.replaceChildren();
  for (const issue of issues) {
    original.append(characters.slice(end, issue.start).join(""));
    const mark = document.createElement("mark");
    mark.textContent = issue.original;
    mark.tabIndex = 0;
    mark.title = "Show suggestions";
    const reveal = () => {
      const select = cards.querySelector(`select[data-offset="${issue.start}"]`);
      select?.closest(".issue").scrollIntoView({ behavior: "smooth", block: "center" });
      select?.focus();
    };
    mark.addEventListener("click", reveal);
    mark.addEventListener("keydown", (event) => { if (event.key === "Enter") reveal(); });
    original.append(mark);
    end = issue.end;
  }
  original.append(characters.slice(end).join(""));
}

/** Render one card per issue: the reason, and a menu of alternatives with their scores. */
function drawOptions(issues) {
  cards.replaceChildren();
  for (const issue of issues) {
    const card = document.createElement("div");
    card.className = "panel issue";

    const description = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = `${issue.original} · ${issue.kind}`;
    const reason = document.createElement("p");
    reason.textContent = issue.reason;
    description.append(title, reason);

    const choice = document.createElement("select");
    choice.setAttribute("aria-label", `Correction for ${issue.original}`);
    choice.dataset.offset = issue.start;
    choice.add(new Option("Keep original", ""));
    for (const alternative of issue.alternatives) {
      const label = `${alternative.text} · score ${alternative.score.toFixed(2)}`;
      choice.add(new Option(label, alternative.text));
    }
    // Preselect only a confident recommendation. Otherwise the default is "Keep original".
    choice.value = issue.recommended ?? "";
    choice.disabled = !issue.alternatives.length;
    card.append(description, choice);
    cards.append(card);
  }
}

textInput.addEventListener("input", resetReview);
glossary.addEventListener("input", resetReview);
document.querySelector("#sample").addEventListener("click", () => {
  textInput.value = "Please chek the weather forecast before you leave. The report is to long, and the Kubernetes cluster lost conection.";
  resetReview();
  textInput.focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const requestRevision = ++revision;
  const input = { text: textInput.value, glossary: glossary.value };
  reviewed = null;
  review.hidden = true;
  checkButton.disabled = true;
  setStatus("Checking text…");
  try {
    const result = await post("/api/check", input);
    if (requestRevision !== revision) return;
    reviewed = input;
    drawOriginal(input.text, result.issues);
    drawOptions(result.issues);
    corrected.textContent = input.text;
    review.hidden = false;
    const count = result.issues.length;
    setStatus(count ? `${count} ${count === 1 ? "issue" : "issues"} to review.` : "No potential errors found.");
  } catch (error) {
    if (requestRevision === revision) setStatus(error.message, true);
  } finally {
    checkButton.disabled = false;
  }
});

// Send the chosen replacements. Menus left on "Keep original" are not sent.
applyButton.addEventListener("click", async () => {
  if (!reviewed) return;
  const requestRevision = revision;
  const selections = Object.fromEntries(
    [...cards.querySelectorAll("select")].filter((choice) => choice.value)
      .map((choice) => [choice.dataset.offset, choice.value]),
  );
  applyButton.disabled = true;
  try {
    const result = await post("/api/apply", { ...reviewed, selections });
    if (requestRevision !== revision) return;
    corrected.textContent = result.corrected;
    const count = Object.keys(selections).length;
    setStatus(count ? `${count} ${count === 1 ? "change" : "changes"} applied.` : "Original text kept.");
  } catch (error) {
    if (requestRevision === revision) setStatus(error.message, true);
  } finally {
    applyButton.disabled = false;
  }
});

// Show the intermediate and final text of both correction orders.
compareButton.addEventListener("click", async () => {
  if (!reviewed) return;
  const requestRevision = revision;
  compareButton.disabled = true;
  try {
    const result = await post("/api/compare", reviewed);
    if (requestRevision !== revision) return;
    const { spell_then_grammar: spellFirst, grammar_then_spell: grammarFirst } = result.strategies;
    document.querySelector("#spell-first-middle").textContent = `After spelling: ${spellFirst.intermediate}`;
    document.querySelector("#spell-first-final").textContent = `Final: ${spellFirst.final}`;
    document.querySelector("#grammar-first-middle").textContent = `After grammar: ${grammarFirst.intermediate}`;
    document.querySelector("#grammar-first-final").textContent = `Final: ${grammarFirst.final}`;
    strategies.hidden = false;
  } catch (error) {
    if (requestRevision === revision) setStatus(error.message, true);
  } finally {
    compareButton.disabled = false;
  }
});
