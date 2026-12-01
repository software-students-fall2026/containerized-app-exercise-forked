const WORDS = ["HELLO", "SIGN", "HAND", "LETTER", "CAMERA", "PYTHON", "DOCKER", "FLASK"];
const MAX_WRONG = 6;
const MIN_CONFIDENCE = 0.6; // ignore predictions the model isn't sure about

const STAGES = [
  "  +---+\n  |   |\n      |\n      |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n      |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n  |   |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|   |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n      |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n /    |\n=======",
  "  +---+\n  |   |\n  O   |\n /|\\  |\n / \\  |\n=======",
];

const drawingEl = document.getElementById("hangman-drawing");
const wordEl = document.getElementById("hangman-word");
const statusEl = document.getElementById("hangman-status");
const wrongEl = document.getElementById("hangman-wrong");
const livesEl = document.getElementById("hangman-lives");

let word = "";
let guessed = new Set();
let wrong = 0;
let over = false;

function newGame() {
  word = WORDS[Math.floor(Math.random() * WORDS.length)];
  guessed = new Set();
  wrong = 0;
  over = false;
  render();
}

function guess(letter) {
  if (over || !/^[A-Z]$/.test(letter) || guessed.has(letter)) return;
  guessed.add(letter);
  if (!word.includes(letter)) wrong += 1;
  render();
}

function render() {
  drawingEl.textContent = STAGES[wrong];
  wordEl.textContent = [...word].map((c) => (guessed.has(c) ? c : "_")).join(" ");
  wrongEl.textContent = [...guessed].filter((c) => !word.includes(c)).join(" ") || "none";
  livesEl.textContent = MAX_WRONG - wrong;

  if ([...word].every((c) => guessed.has(c))) {
    over = true;
    statusEl.textContent = "You win!";
  } else if (wrong >= MAX_WRONG) {
    over = true;
    statusEl.textContent = `You lose! The word was ${word}.`;
  } else {
    statusEl.textContent = "Sign or type a letter to guess.";
  }
}

// Letters signed at the camera (sent by index.js after each prediction)
window.addEventListener("letter-predicted", (event) => {
  const { letter, confidence } = event.detail;
  if (letter && confidence >= MIN_CONFIDENCE) guess(letter.toUpperCase());
});

document.addEventListener("keydown", (event) => guess(event.key.toUpperCase()));
document.getElementById("hangman-new").onclick = newGame;
newGame();