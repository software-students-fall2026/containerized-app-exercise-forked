const WORDS = ["HELLO", "SIGN", "HAND", "LETTER", "CAMERA", "PYTHON", "DOCKER", "FLASK"];
const MAX_WRONG = 6;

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
    statusEl.textContent = "Type a letter to guess.";
  }
}

document.addEventListener("keydown", (event) => guess(event.key.toUpperCase()));
document.getElementById("hangman-new").onclick = newGame;
newGame();