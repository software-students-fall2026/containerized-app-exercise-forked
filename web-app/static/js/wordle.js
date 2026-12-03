const WORD_LENGTH = 5;
const MAX_GUESSES = 6;
const MIN_CONFIDENCE = 0.6;
const HOLD_COUNT = 3;

const KEYBOARD_ROWS = [
  ["Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
  ["A", "S", "D", "F", "G", "H", "J", "K", "L"],
  ["Z", "X", "C", "V", "B", "N", "M"],
];

const STATE_PRIORITY = { absent: 1, present: 2, correct: 3 };

const FALLBACK_WORDS = [
  "APPLE", "BRAIN", "CHAIR", "DANCE", "EARTH",
  "FLAME", "GRAPE", "HOUSE", "LIGHT", "MUSIC",
  "OCEAN", "PLANT", "SMILE", "TRAIN", "WATER",
];

const boardEl = document.getElementById("wordle-board");
const keyboardEl = document.getElementById("wordle-keyboard");
const statusEl = document.getElementById("wordle-status");
const pendingEl = document.getElementById("wordle-pending");
const scoreEl = document.getElementById("wordle-score");

let wordPool = [];
let validCache = new Set();
let word = "";
let guesses = [];
let letterStates = {};
let currentGuess = "";
let over = false;
let checking = false;
let notice = "";
let lastLetter = null;
let streak = 0;
let wins = 0;
let losses = 0;

async function loadScore() {
  const response = await fetch("/api/wordle/score");
  if (!response.ok) return;
  const data = await response.json();
  wins = data.wins;
  losses = data.losses;
  render();
}

async function recordResult(result) {
  const response = await fetch("/api/wordle/score", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ result }),
  });
  if (!response.ok) return;
  const data = await response.json();
  wins = data.wins;
  losses = data.losses;
  render();
}

async function loadWords() {
  try {
    const response = await fetch("/static/data/words.json");
    const data = await response.json();
    const valid = new Set();

    for (const list of Object.values(data)) {
      for (const item of list) {
        const upper = item.toUpperCase();
        if (upper.length === WORD_LENGTH && /^[A-IK-Y]+$/.test(upper)) {
          valid.add(upper);
        }
      }
    }

    wordPool = valid.size > 0 ? [...valid] : FALLBACK_WORDS;
  } catch {
    wordPool = FALLBACK_WORDS;
  }

  validCache = new Set(wordPool);
  newGame();
}

async function isRealWord(guess) {
  if (validCache.has(guess)) return true;

  try {
    const response = await fetch(
      `https://api.dictionaryapi.dev/api/v2/entries/en/${guess.toLowerCase()}`
    );
    if (response.ok) {
      validCache.add(guess);
      return true;
    }
    return false;
  } catch {
    return true;
  }
}

function newGame() {
  word = wordPool[Math.floor(Math.random() * wordPool.length)];
  guesses = [];
  letterStates = {};
  currentGuess = "";
  over = false;
  checking = false;
  notice = "";
  lastLetter = null;
  streak = 0;
  pendingEl.textContent = "—";
  render();
}

function checkGuess(guess, target) {
  const states = Array(WORD_LENGTH).fill("absent");
  const remaining = [...target];
  const letters = [...guess];

  for (let i = 0; i < WORD_LENGTH; i++) {
    if (letters[i] === remaining[i]) {
      states[i] = "correct";
      remaining[i] = null;
      letters[i] = null;
    }
  }

  for (let i = 0; i < WORD_LENGTH; i++) {
    if (letters[i] === null) continue;
    const idx = remaining.indexOf(letters[i]);
    if (idx !== -1) {
      states[i] = "present";
      remaining[idx] = null;
    }
  }

  return states;
}

function updateKeyStates(guess, states) {
  for (let i = 0; i < WORD_LENGTH; i++) {
    const letter = guess[i];
    const nextState = states[i];
    const current = letterStates[letter];

    if (!current || STATE_PRIORITY[nextState] > STATE_PRIORITY[current]) {
      letterStates[letter] = nextState;
    }
  }
}

function addLetter(letter) {
  if (over || checking || !/^[A-IK-Y]$/.test(letter)) return;
  if (currentGuess.length >= WORD_LENGTH) {
    notice = "Row full — press Submit or Backspace.";
    render();
    return;
  }
  currentGuess += letter;
  notice = "";
  render();
}

function removeLetter() {
  if (over || checking || currentGuess.length === 0) return;
  currentGuess = currentGuess.slice(0, -1);
  notice = "";
  render();
}

async function submitGuess() {
  if (over || checking) return;
  if (currentGuess.length < WORD_LENGTH) {
    notice = `Need ${WORD_LENGTH - currentGuess.length} more letter(s).`;
    render();
    return;
  }

  checking = true;
  notice = "Checking word...";
  render();

  const valid = await isRealWord(currentGuess);
  checking = false;

  if (!valid) {
    notice = `${currentGuess} is not a real word.`;
    render();
    return;
  }

  const states = checkGuess(currentGuess, word);
  guesses.push({ word: currentGuess, states });
  updateKeyStates(currentGuess, states);

  if (currentGuess === word) {
    over = true;
    notice = "You win!";
    recordResult("win");
  } else if (guesses.length >= MAX_GUESSES) {
    over = true;
    notice = `You lose! The word was ${word}.`;
    recordResult("loss");
  } else {
    notice = "";
  }

  currentGuess = "";
  render();
}

function renderKeyboard() {
  keyboardEl.replaceChildren();

  for (const rowLetters of KEYBOARD_ROWS) {
    const row = document.createElement("div");
    row.className = "wordle-key-row";

    for (const letter of rowLetters) {
      const keyBtn = document.createElement("button");
      keyBtn.type = "button";
      keyBtn.className = "wordle-key";
      keyBtn.textContent = letter;

      if (letter === "J" || letter === "Z") {
        keyBtn.disabled = true;
        keyBtn.classList.add("disabled-asl");
        keyBtn.title = "J and Z require motion in ASL";
      } else {
        if (letterStates[letter]) {
          keyBtn.classList.add(letterStates[letter]);
        }
        keyBtn.onclick = () => addLetter(letter);
      }

      row.appendChild(keyBtn);
    }

    keyboardEl.appendChild(row);
  }
}

function render() {
  boardEl.replaceChildren();

  for (let r = 0; r < MAX_GUESSES; r++) {
    const row = document.createElement("div");
    row.className = "wordle-row";

    for (let c = 0; c < WORD_LENGTH; c++) {
      const tile = document.createElement("div");
      tile.className = "wordle-tile";

      if (r < guesses.length) {
        tile.textContent = guesses[r].word[c];
        tile.classList.add(guesses[r].states[c]);
      } else if (r === guesses.length && c < currentGuess.length) {
        tile.textContent = currentGuess[c];
      }

      row.appendChild(tile);
    }

    boardEl.appendChild(row);
  }

  renderKeyboard();
  statusEl.textContent = notice || "Sign a 5-letter word and hold each letter, or type it.";
  scoreEl.textContent = `${wins} won · ${losses} lost`;
}

window.addEventListener("letter-predicted", (event) => {
  const { letter, confidence } = event.detail;
  if (!letter || confidence < MIN_CONFIDENCE) {
    lastLetter = null;
    streak = 0;
    pendingEl.textContent = "—";
    return;
  }

  const upper = letter.toUpperCase();
  streak = upper === lastLetter ? streak + 1 : 1;
  lastLetter = upper;
  pendingEl.textContent = `${upper} (${Math.min(streak, HOLD_COUNT)}/${HOLD_COUNT})`;

  if (streak === HOLD_COUNT) {
    addLetter(upper);
    streak = 0;
    lastLetter = null;
  }
});

document.addEventListener("keydown", (event) => {
  const key = event.key.toUpperCase();
  if (key === "ENTER") submitGuess();
  else if (key === "BACKSPACE") removeLetter();
  else addLetter(key);
});

document.getElementById("wordle-backspace").onclick = removeLetter;
document.getElementById("wordle-submit").onclick = submitGuess;
document.getElementById("wordle-new").onclick = newGame;

loadScore();
loadWords();