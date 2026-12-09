# 🤖 YouTube AI Downloader Agent (Playwright + Gemini + Chrome Extension)

An AI-powered Browser Automation Agent that downloads YouTube songs/videos in **MP3** or **MP4** using **Playwright**, **Google Gemini**, and a **Chrome Extension** that integrates directly into YouTube.

## ✨ Features
- **YouTube Chrome Extension:** Shows a compact **🤖** icon only while watching a YouTube video (`/watch`), with MP3/MP4 format selection, quality picker, song title display, and a live percentage progress bar inside the Download button.
- **Dynamic AI Agent (No Hardcoded Selectors):** Uses Gemini (`gemini-3.5-flash-lite`) in a `Thought -> Action -> Observation` loop over simplified DOM elements.
- **Pop-up & Download Handling:** Automatically closes unexpected ad tabs and captures downloads reliably via Playwright.
- **Human-in-the-Loop (HITL):** Pauses and alerts the user if a CAPTCHA appears, then resumes on confirmation.
- **CLI & Streamlit UI:** Also works standalone via CLI or Streamlit web UI.

---

## 🚀 Setup Guide (For Any User)

### 1. Clone the Repository
```powershell
git clone https://github.com/TanujWarwade/youtube-ai-downloader-agent.git
cd youtube-ai-downloader-agent
```

### 2. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

### 3. Add Your Own Gemini API Key
Copy `.env.example` to `.env` and add your free API key from [Google AI Studio](https://aistudio.google.com/):
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Start the Local Agent Server
Double-click `start_agent.bat` **or** run:
```powershell
.\.venv\Scripts\python.exe server.py
```

### 5. Load the Chrome Extension
1. Open Chrome and go to `chrome://extensions/`
2. Enable **Developer mode** (top-right)
3. Click **Load unpacked** and select the `extension` folder
4. Play any YouTube video and click the **🤖** icon in the bottom-right corner!

---

## 🖥️ Optional: CLI & Streamlit Modes
```powershell
# CLI Mode (reads YouTube URL from clipboard or prompt)
.\.venv\Scripts\python.exe app.py --cli

# Streamlit Web UI
.\.venv\Scripts\python.exe -m streamlit run app.py
```
