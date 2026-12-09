const API_BASE = "http://127.0.0.1:8765";
let selectedFormat = "mp3";

const QUALITY_OPTIONS = {
  mp3: ["320kbps", "192kbps", "128kbps"],
  mp4: ["1080p", "720p", "480p", "360p"],
};

function updateQuality() {
  const select = document.getElementById("quality");
  select.innerHTML = QUALITY_OPTIONS[selectedFormat]
    .map((q) => `<option value="${q}">${q}</option>`)
    .join("");
}

document.addEventListener("DOMContentLoaded", async () => {
  updateQuality();

  const mp3Btn = document.getElementById("fmt-mp3");
  const mp4Btn = document.getElementById("fmt-mp4");
  const statusEl = document.getElementById("status");
  const dlBtn = document.getElementById("dl-btn");

  mp3Btn.onclick = () => {
    selectedFormat = "mp3";
    mp3Btn.classList.add("active");
    mp4Btn.classList.remove("active");
    updateQuality();
  };

  mp4Btn.onclick = () => {
    selectedFormat = "mp4";
    mp4Btn.classList.add("active");
    mp3Btn.classList.remove("active");
    updateQuality();
  };

  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const url = tab?.url || "";
  const titleEl = document.getElementById("song-title");
  if (titleEl) {
    const cleanTitle = (tab?.title || "").replace(/ - YouTube$/, "").trim();
    titleEl.textContent = cleanTitle ? `🎵 ${cleanTitle}` : "Open a YouTube video";
  }

  dlBtn.onclick = async () => {
    const quality = document.getElementById("quality").value;
    statusEl.textContent = `Starting ${selectedFormat.toUpperCase()} (${quality})...`;

    try {
      const res = await fetch(`${API_BASE}/download`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url, format: selectedFormat, quality })
      });
      const data = await res.json();
      if (!res.ok) {
        statusEl.textContent = data.error || "Open a YouTube video first.";
        return;
      }

      if (tab?.id) {
        chrome.tabs.sendMessage(tab.id, {
          type: "OPEN_AGENT_PANEL",
          jobId: data.job_id
        }).catch(() => {});
      }

      statusEl.textContent = "⏳ Downloading...";
    } catch (err) {
      statusEl.textContent = "Server offline! Run server.py";
    }
  };
});
