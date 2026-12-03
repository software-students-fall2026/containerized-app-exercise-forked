const video = document.getElementById("camera");
const startButton = document.getElementById("start");
const stopButton = document.getElementById("stop");
const message = document.getElementById("message");
const historyStatus = document.getElementById("historyStatus");
const list = document.getElementById("predictions");
const result = document.getElementById("result");
const bubbles = document.getElementById("bubbles");

const canvas = document.createElement("canvas");

let stream = null;
let inFlight = false;

startButton.addEventListener("click", async () => {
  startButton.disabled = true;
  message.textContent = "";

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });

    video.srcObject = stream;
    stopButton.disabled = false;
  } catch (error) {
    message.textContent = `Could not access camera: ${error.message}`;
    startButton.disabled = false;
  }
});

stopButton.addEventListener("click", () => {
  stream?.getTracks().forEach((track) => track.stop());
  stream = null;
  video.srcObject = null;

  startButton.disabled = false;
  stopButton.disabled = true;
});

// Each prediction uses a short burst of frames; the ML client votes on the letter.
// Each frame costs ~80 ms on the server, so more frames = steadier but laggier.
const FRAMES_PER_PREDICTION = 3;
const FRAME_GAP_MS = 60;
// How often to check whether the last prediction finished and start the next.
const POLL_MS = 100;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Grab the current video frame as a JPEG, mirrored (selfie view) to match
// the images the model is evaluated on.
function captureFrame() {
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const context = canvas.getContext("2d");
  context.setTransform(-1, 0, 0, 1, canvas.width, 0);
  context.drawImage(video, 0, 0);
  context.setTransform(1, 0, 0, 1, 0, 0);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg"));
}

setInterval(async () => {
  if (!stream || !video.videoWidth || inFlight) return;
  inFlight = true;

  try {
    const form = new FormData();
    for (let i = 0; i < FRAMES_PER_PREDICTION; i++) {
      if (i > 0) await sleep(FRAME_GAP_MS);
      if (!stream) return;
      const blob = await captureFrame();
      if (blob) form.append("frame", blob, `frame${i}.jpg`);
    }
    if (!form.has("frame")) return;

    const response = await fetch("/api/frame", { method: "POST", body: form });
    const data = await response.json().catch(() => ({}));

    if (!stream) return;

    if (!response.ok) {
      message.textContent = data.error || "Prediction failed.";
      return;
    }

    message.textContent = "";
    result.textContent = data.letter || data.text || "";
    window.dispatchEvent(new CustomEvent("letter-predicted", { detail: data }));

    // Update the side panels without holding up the next prediction.
    refreshLetters();
    refreshBubbles();
  } catch (error) {
    if (stream) {
      message.textContent = `Network error: ${error.message}`;
    }
  } finally {
    inFlight = false;
  }
}, POLL_MS);

async function refreshLetters() {
  if (!list) return; // not on this page (e.g. the hangman page)

  const response = await fetch("/api/predictions");
  if (!response.ok) {
    list.innerHTML = "<li>Database error: check that MongoDB is running.</li>";
    return;
  }
  const letters = await response.json();

  list.replaceChildren();

  if (letters.length === 0) {
    const item = document.createElement("li");
    item.textContent = "No letters yet.";
    list.appendChild(item);
    return;
  }

  for (const letter of letters) {
    const percent = Math.round(letter.confidence * 100);
    const item = document.createElement("li");
    const label = document.createElement("strong");

    label.textContent = letter.letter;
    item.append(label, ` (${percent}%)`);
    list.appendChild(item);
  }
}

async function refreshBubbles() {
  if (!bubbles) return; // not on this page (e.g. the hangman page)

  const response = await fetch("/api/stats/letters");
  if (!response.ok) return;
  const stats = await response.json();

  bubbles.replaceChildren();
  if (stats.length === 0) return;

  const max = stats[0].count;

  for (const stat of stats) {
    const size = 40 + (stat.count / max) * 80;
    const bubble = document.createElement("div");

    bubble.className = "bubble";
    bubble.style.width = `${size}px`;
    bubble.style.height = `${size}px`;
    bubble.style.fontSize = `${size / 3}px`;
    bubble.textContent = stat.letter;
    bubble.title = `${stat.letter}: ${stat.count} times`;
    bubbles.appendChild(bubble);
  }
}

document.getElementById("seedBtn")?.addEventListener("click", async () => {
  const response = await fetch("/api/seed", { method: "POST" });
  if (!response.ok) {
    historyStatus.textContent = "Failed to load.";
    return;
  }
  historyStatus.textContent = "Loaded sample letters.";
  await refreshLetters();
  await refreshBubbles();
});

document.getElementById("clearBtn")?.addEventListener("click", async () => {
  const response = await fetch("/api/predictions", { method: "DELETE" });
  if (!response.ok) {
    historyStatus.textContent = "Failed to clear.";
    return;
  }
  historyStatus.textContent = "Cleared predictions.";
  await refreshLetters();
  await refreshBubbles();
});

refreshLetters();
refreshBubbles();