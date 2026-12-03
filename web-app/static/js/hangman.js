const MAX_WRONG = 6;
const MIN_CONFIDENCE = 0.4;
const HOLD_COUNT = 3;
const MAX_MISSES = 1;

const STAGES = [
  "  +---+\n  |   |\n      |\n      |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n      |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n  |   |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|   |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n=======",
];

const categoryEl = document.getElementById("hangman-category");
const drawingEl = document.getElementById("hangman-drawing");
const wordEl = document.getElementById("hangman-word");
const statusEl = document.getElementById("hangman-status");
const wrongEl = document.getElementById("hangman-wrong");
const livesEl = document.getElementById("hangman-lives");
const pendingEl = document.getElementById("hangman-pending");
const scoreEl = document.getElementById("hangman-score");

let categories = {};
let category = "";
let word = "";
let guessed = new Set();
let wrong = 0;
let over = false;
let notice = "";
let lastLetter = null;
let streak = 0;
let wins = 0;
let losses = 0;
let misses = 0;

async function loadWords() {
  const response = await fetch("/static/data/words.json");
  const data = await response.json();

  for (const [name, list] of Object.entries(data)) {
    const valid = list.filter((w) => /^[A-IK-Y]+$/.test(w));

    if (valid.length > 0) categories[name] = valid;
  }

  newGame();
}

function newGame() {
  const names = Object.keys(categories);
  category = names[Math.floor(Math.random() * names.length)];
  const list = categories[category];

  word = list[Math.floor(Math.random() * list.length)];
  guessed = new Set();
  wrong = 0;
  over = false;
  notice = "";
  lastLetter = null;
  streak = 0;
  misses = 0;
  pendingEl.textContent = "—";

  render();
}

function guess(letter) {
  if (over || !/^[A-Z]$/.test(letter)) return;

  if (guessed.has(letter)) {
    notice = `You already tried ${letter}.`;
    render();
    return;
  }

  guessed.add(letter);
  if (word.includes(letter)) {
    notice = `${letter} is in the word!`;
  } else {
    wrong += 1;
    notice = `No ${letter}.`;
  }

  render();
}

function render() {
  categoryEl.textContent = category;
  drawingEl.textContent = STAGES[wrong];
  wordEl.textContent = [...word]
    .map((c) => (guessed.has(c) ? c : "_"))
    .join(" ");
  wrongEl.textContent =
    [...guessed].filter((c) => !word.includes(c)).join(" ") || "none";
  livesEl.textContent = MAX_WRONG - wrong;

  if ([...word].every((c) => guessed.has(c))) {
    if (!over) {
      wins += 1;
      recordResult("win");
    }
    over = true;
    statusEl.textContent = "You win!";
  } else if (wrong >= MAX_WRONG) {
    if (!over) {
      losses += 1;
      recordResult("loss");
    }
    over = true;
    statusEl.textContent = `You lose! The word was ${word}.`;
  } else {
    statusEl.textContent = notice || "Sign a letter and hold it, or type it.";
  }

  scoreEl.textContent = `${wins} won · ${losses} lost`;
}

window.addEventListener("letter-predicted", (event) => {
  const { letter, confidence } = event.detail;
  const percent = Math.round((confidence || 0) * 100);

  if (!letter || confidence < MIN_CONFIDENCE) {
    misses += 1;
    if (misses > MAX_MISSES) {
      lastLetter = null;
      streak = 0;
      pendingEl.textContent = letter ? `${letter.toUpperCase()} too unsure (${percent}%)` : "—";
    }
    return;
  }

  misses = 0;
  const upper = letter.toUpperCase();
  streak = upper === lastLetter ? streak + 1 : 1;
  lastLetter = upper;
  pendingEl.textContent = `${upper} ${percent}% (${Math.min(streak, HOLD_COUNT)}/${HOLD_COUNT})`;
  if (streak === HOLD_COUNT) guess(upper);
});

document.addEventListener("keydown", (event) => guess(event.key.toUpperCase()));
document.getElementById("hangman-new").onclick = newGame;

async function loadScore() {
  const response = await fetch("/api/hangman/score");
  if (!response.ok) return;
  const data = await response.json();
  wins = data.wins || 0;
  losses = data.losses || 0;
  scoreEl.textContent = `${wins} won · ${losses} lost`;
}

async function recordResult(result) {
  const response = await fetch("/api/hangman/score", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ result }),
  });
  if (!response.ok) return;
  const data = await response.json();
  wins = data.wins;
  losses = data.losses;
  scoreEl.textContent = `${wins} won · ${losses} lost`;
}

loadScore();
loadWords();
