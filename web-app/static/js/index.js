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

setInterval(() => {
  if (!stream || !video.videoWidth || inFlight) return;
  inFlight = true;

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);

  canvas.toBlob(async (blob) => {
    if (!blob || !stream) {
      inFlight = false;
      return;
    }

    try {
      const form = new FormData();
      form.append("frame", blob, "frame.jpg");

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

      await refreshLetters();
      await refreshBubbles();
    } catch (error) {
      if (stream) {
        message.textContent = `Network error: ${error.message}`;
      }
    } finally {
      inFlight = false;
    }
  }, "image/jpeg");
}, 1000);

async function refreshLetters() {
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

document.getElementById("seedBtn").onclick = async () => {
  const response = await fetch("/api/seed", { method: "POST" });
  if (!response.ok) {
    historyStatus.textContent = "Failed to load.";
    return;
  }
  historyStatus.textContent = "Loaded sample letters.";
  await refreshLetters();
  await refreshBubbles();
};

document.getElementById("clearBtn").onclick = async () => {
  const response = await fetch("/api/predictions", { method: "DELETE" });
  if (!response.ok) {
    historyStatus.textContent = "Failed to clear.";
    return;
  }
  historyStatus.textContent = "Cleared predictions.";
  await refreshLetters();
  await refreshBubbles();
};

refreshLetters();
refreshBubbles();