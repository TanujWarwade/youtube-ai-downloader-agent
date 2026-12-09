"""
app.py - CLI & Streamlit UI entrypoint for the YouTube-to-MP3 Browser Automation AI Agent.
"""

import argparse
import threading
import pyperclip
import streamlit as st

from agent import YouTubeDownloadAgent
from config import TARGET_WEBSITE_URL, is_valid_youtube_url


def run_cli(url_arg: str | None = None) -> None:
    """Run the agent in interactive CLI mode."""
    url = url_arg or pyperclip.paste().strip()
    if not is_valid_youtube_url(url):
        url = input("Clipboard did not contain a valid YouTube URL.\nEnter YouTube URL: ").strip()

    if not is_valid_youtube_url(url):
        print(f"[Error] Invalid YouTube URL: {url}")
        return

    print(f"[Input] Valid YouTube URL: {url}")
    agent = YouTubeDownloadAgent(log_fn=print)
    saved_path = agent.run(url)

    if saved_path:
        print(f"\n[Success] Song saved to: {saved_path}")
    else:
        print("\n[Finished] Agent stopped without capturing a download.")


def run_streamlit() -> None:
    """Run the agent with a live Streamlit UI."""
    st.set_page_config(page_title="AI Browser Downloader", page_icon="🎵", layout="centered")
    st.title("🎵 YouTube-to-MP3 AI Browser Agent")
    st.caption("Powered by Playwright + Gemini ReAct Loop")

    if "logs" not in st.session_state:
        st.session_state.logs = []
    if "hitl_event" not in st.session_state:
        st.session_state.hitl_event = None
    if "hitl_msg" not in st.session_state:
        st.session_state.hitl_msg = ""

    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("📋 Paste Clipboard"):
            st.session_state.url_input = pyperclip.paste().strip()

    url = st.text_input("YouTube URL", key="url_input", placeholder="https://www.youtube.com/watch?v=...")
    target_site = st.text_input("Target Converter Website", value=TARGET_WEBSITE_URL)

    if st.button("🚀 Start AI Agent", type="primary"):
        if not is_valid_youtube_url(url):
            st.error("Please enter a valid YouTube URL.")
            return

        st.session_state.logs = []
        log_box = st.empty()

        def ui_log(msg: str) -> None:
            st.session_state.logs.append(msg)
            log_box.code("\n".join(st.session_state.logs), language="text")

        def ui_hitl(msg: str) -> None:
            event = threading.Event()
            st.session_state.hitl_event = event
            st.session_state.hitl_msg = msg
            ui_log(f"[HITL PAUSE] {msg}")
            event.wait()

        with st.spinner("Agent is running in visible Chromium..."):
            agent = YouTubeDownloadAgent(log_fn=ui_log, hitl_callback=ui_hitl)
            saved_path = agent.run(url, target_website=target_site)

        if saved_path:
            st.success(f"Downloaded successfully: `{saved_path}`")
        else:
            st.warning("Agent finished without capturing a download.")

    if st.session_state.hitl_event and not st.session_state.hitl_event.is_set():
        st.warning(f"Action Required: {st.session_state.hitl_msg}")
        if st.button("✅ I Solved the CAPTCHA — Resume"):
            st.session_state.hitl_event.set()
            st.session_state.hitl_event = None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YouTube-to-MP3 AI Browser Agent")
    parser.add_argument("--cli", action="store_true", help="Run in CLI mode instead of Streamlit")
    parser.add_argument("--url", type=str, default=None, help="YouTube URL (optional in CLI mode)")
    args, _ = parser.parse_known_args()

    if args.cli:
        run_cli(args.url)
    else:
        run_streamlit()
