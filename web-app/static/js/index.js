const video = document.getElementById("camera");
const startButton = document.getElementById("start");
const stopButton = document.getElementById("stop");
const message = document.getElementById("message");
const list = document.getElementById("predictions");
const result = document.getElementById("result");
const seedButton = document.getElementById("seedBtn");

const canvas = document.createElement("canvas");

let stream = null;

startButton.addEventListener("click", async () => {
  startButton.disabled = true;
  message.textContent = "";

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 400, height: 400 },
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

setInterval(async () => {
  if (!stream) return;
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);

  canvas.toBlob(async (blob) => {
    const form = new FormData();
    form.append("frame", blob, "frame.jpg");

    const response = await fetch("/api/frame", { method: "POST", body: form });

    const data = await response.json();

    if (!response.ok) {
      message.textContent = data.error || "Prediction failed.";
      return;
    }

    result.textContent = data.letter;
  }, "image/jpeg");
  await refreshLetters();
}, 1000);

async function refreshLetters() {
  const response = await fetch("/api/predictions");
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

document.getElementById("seedBtn").onclick = async () => {
  await fetch("/api/seed", { method: "POST" });
  await refreshLetters();
  await refreshBubbles();
};

const bubbles = document.getElementById("bubbles");

async function refreshBubbles() {
  const response = await fetch("/api/stats/letters");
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

refreshBubbles();