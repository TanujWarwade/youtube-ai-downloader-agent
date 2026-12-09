const API_BASE = "http://127.0.0.1:8765";
let activePoll = null;
let selectedFormat = "mp3";

const QUALITY_OPTIONS = {
  mp3: ["320kbps", "192kbps", "128kbps"],
  mp4: ["1080p", "720p", "480p", "360p"],
};

function ensureFloatingButton() {
  const isWatching = window.location.pathname.startsWith("/watch");
  const existingFab = document.getElementById("yt-ai-fab");
  const existingPanel = document.getElementById("yt-ai-panel");

  if (!isWatching) {
    if (existingFab) existingFab.remove();
    if (existingPanel) existingPanel.remove();
    return;
  }

  if (existingFab || existingPanel) return;

  const fab = document.createElement("button");
  fab.id = "yt-ai-fab";
  fab.className = "yt-ai-fab";
  fab.title = "AI Downloader";
  fab.innerHTML = "🤖";
  fab.onclick = () => openAgentPanel();
  document.body.appendChild(fab);
}

function updateQualityDropdown() {
  const select = document.getElementById("yt-ai-quality");
  if (!select) return;
  select.innerHTML = QUALITY_OPTIONS[selectedFormat]
    .map((q) => `<option value="${q}">${q}</option>`)
    .join("");
}

function getSongTitle() {
  const heading = document.querySelector("h1.ytd-watch-metadata yt-formatted-string");
  const raw = heading?.textContent?.trim() || document.title.replace(/ - YouTube$/, "").trim();
  return raw || "Open a YouTube video";
}

function updateSongTitle() {
  const el = document.getElementById("yt-ai-song-title");
  if (!el) return;
  const nextTitle = `🎵 ${getSongTitle()}`;
  if (el.textContent !== nextTitle) {
    el.textContent = nextTitle;
  }
}

function openAgentPanel(existingJobId = null) {
  const fab = document.getElementById("yt-ai-fab");
  if (fab) fab.remove();

  let panel = document.getElementById("yt-ai-panel");
  if (!panel) {
    panel = document.createElement("div");
    panel.id = "yt-ai-panel";
    panel.className = "yt-ai-panel";
    panel.innerHTML = `
      <div class="yt-ai-panel-header">
        <div class="yt-ai-panel-title">🤖 AI Downloader</div>
        <button id="yt-ai-close-btn" class="yt-ai-close-btn" title="Minimize">✕</button>
      </div>
      <div id="yt-ai-song-title" class="yt-ai-song-title"></div>
      <div class="yt-ai-row">
        <button id="yt-fmt-mp3" class="yt-ai-fmt-btn active">🎵 MP3</button>
        <button id="yt-fmt-mp4" class="yt-ai-fmt-btn">🎬 MP4</button>
      </div>
      <select id="yt-ai-quality" class="yt-ai-select"></select>
      <button id="yt-ai-start-btn" class="yt-ai-run-btn">
        <span id="yt-ai-btn-fill" class="yt-ai-btn-fill"></span>
        <span id="yt-ai-btn-label" class="yt-ai-btn-label">⬇️ Download</span>
      </button>
      <div id="yt-ai-status" class="yt-ai-status-text"></div>
      <div id="yt-ai-hitl-area"></div>
    `;
    document.body.appendChild(panel);

    updateSongTitle();
    updateQualityDropdown();

    const mp3Btn = document.getElementById("yt-fmt-mp3");
    const mp4Btn = document.getElementById("yt-fmt-mp4");

    mp3Btn.onclick = () => {
      selectedFormat = "mp3";
      mp3Btn.classList.add("active");
      mp4Btn.classList.remove("active");
      updateQualityDropdown();
    };

    mp4Btn.onclick = () => {
      selectedFormat = "mp4";
      mp4Btn.classList.add("active");
      mp3Btn.classList.remove("active");
      updateQualityDropdown();
    };

    document.getElementById("yt-ai-close-btn").onclick = () => {
      panel.remove();
      ensureFloatingButton();
    };

    document.getElementById("yt-ai-start-btn").onclick = () => triggerDownload();
  }

  if (existingJobId) {
    pollJob(existingJobId);
  }
}

function setDownloadButtonProgress(percent, label) {
  const fill = document.getElementById("yt-ai-btn-fill");
  const text = document.getElementById("yt-ai-btn-label");
  if (fill) fill.style.width = `${percent}%`;
  if (text) text.textContent = label;
}

async function pollJob(jobId) {
  if (activePoll) clearInterval(activePoll);

  const statusEl = document.getElementById("yt-ai-status");
  const hitlArea = document.getElementById("yt-ai-hitl-area");
  const startBtn = document.getElementById("yt-ai-start-btn");
  if (startBtn) startBtn.disabled = true;
  setDownloadButtonProgress(5, "⏳ 5%");
  if (statusEl) statusEl.textContent = "";

  activePoll = setInterval(async () => {
    try {
      const res = await fetch(`${API_BASE}/status/${jobId}`);
      const data = await res.json();
      const pct = typeof data.progress === "number" ? data.progress : 10;

      if (data.status === "running") {
        setDownloadButtonProgress(pct, `⏳ Downloading... ${pct}%`);
      }

      if (data.status === "waiting_human") {
        setDownloadButtonProgress(pct, `⚠️ CAPTCHA (${pct}%)`);
        if (statusEl) statusEl.textContent = "Solve CAPTCHA in browser";
        hitlArea.innerHTML = `<button id="yt-ai-resume-btn" class="yt-ai-resume-btn">✅ Solved — Resume</button>`;
        document.getElementById("yt-ai-resume-btn").onclick = async () => {
          await fetch(`${API_BASE}/resume/${jobId}`, { method: "POST" });
          hitlArea.innerHTML = "";
          if (statusEl) statusEl.textContent = "";
        };
      } else {
        hitlArea.innerHTML = "";
      }

      if (data.status === "completed") {
        clearInterval(activePoll);
        activePoll = null;
        setDownloadButtonProgress(100, "✅ Downloaded 100%");
        if (startBtn) startBtn.disabled = false;
        if (statusEl) {
          statusEl.style.color = "#4ade80";
          statusEl.textContent = `Saved: ${data.saved_file.split(/[\\/]/).pop()}`;
        }
        setTimeout(() => {
          setDownloadButtonProgress(0, "⬇️ Download");
        }, 3000);
      } else if (data.status === "failed") {
        clearInterval(activePoll);
        activePoll = null;
        setDownloadButtonProgress(0, "⬇️ Download");
        if (startBtn) startBtn.disabled = false;
        if (statusEl) {
          statusEl.style.color = "#f87171";
          statusEl.textContent = "❌ Download failed. Try again.";
        }
      }
    } catch (err) {
      clearInterval(activePoll);
      activePoll = null;
      setDownloadButtonProgress(0, "⬇️ Download");
      if (startBtn) startBtn.disabled = false;
      if (statusEl) {
        statusEl.style.color = "#f87171";
        statusEl.textContent = "Server offline (run server.py)";
      }
    }
  }, 1000);
}

async function triggerDownload() {
  openAgentPanel();
  const url = window.location.href;
  const quality = document.getElementById("yt-ai-quality")?.value || "320kbps";
  const statusEl = document.getElementById("yt-ai-status");
  if (statusEl) {
    statusEl.style.color = "#a1a1aa";
    statusEl.textContent = `⏳ Starting ${selectedFormat.toUpperCase()} (${quality})...`;
  }

  try {
    const res = await fetch(`${API_BASE}/download`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, format: selectedFormat, quality })
    });
    const data = await res.json();
    if (!res.ok) {
      if (statusEl) {
        statusEl.style.color = "#f87171";
        statusEl.textContent = data.error || "Invalid YouTube URL";
      }
      return;
    }
    pollJob(data.job_id);
  } catch (err) {
    if (statusEl) {
      statusEl.style.color = "#f87171";
      statusEl.textContent = "Server offline! Run server.py";
    }
  }
}

chrome.runtime.onMessage.addListener((msg) => {
  if (msg.type === "OPEN_AGENT_PANEL") {
    openAgentPanel(msg.jobId || null);
  }
});

ensureFloatingButton();
let observerTimer = null;
const observer = new MutationObserver(() => {
  if (observerTimer) return;
  observerTimer = setTimeout(() => {
    observerTimer = null;
    ensureFloatingButton();
    updateSongTitle();
  }, 400);
});
observer.observe(document.body, { childList: true, subtree: true });
