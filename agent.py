"""
agent.py - Gemini-powered ReAct (Thought -> Action -> Observation) Browser Automation Agent.
"""

import json
import time
from typing import Callable, Literal, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

from browser_tools import BrowserController
from config import GEMINI_API_KEY, GEMINI_MODEL, MAX_STEPS, TARGET_WEBSITE_URL


class AgentAction(BaseModel):
    """Structured output schema for the Gemini planner."""
    thought: str = Field(description="Brief reasoning about the current page state and next step.")
    action: Literal["type", "click", "select", "download_click", "wait", "ask_human", "done"] = Field(
        description="The next action to execute."
    )
    element_id: Optional[int] = Field(
        default=None,
        description="The numeric `id` of the target element for type, click, select, or download_click."
    )
    text: Optional[str] = Field(
        default=None,
        description="Text to type for 'type', option label/value for 'select', or message for 'ask_human'/'done'."
    )


SYSTEM_PROMPT = """You are a Browser Automation AI Agent.
Your goal is to download a YouTube song/video in the requested format and quality using the open converter website.

Workflow:
1. Find the YouTube URL input box and `type` the provided YouTube URL into it.
2. Before clicking Convert/Download, check if the requested format (MP3 or MP4) and quality need to be selected:
   - For `<select>` elements (`tag: "select"`), use `select` with `element_id` and `text` (e.g. `"MP4"`, `"1080p"`, `"320k"`).
   - For custom div/button dropdowns, use `click` on the dropdown and then `click` on the matching option.
3. Click the Convert / Fetch / Submit / Download button (`click`).
4. If the page is still converting or loading, use `wait`.
5. When the final Download button/link appears (if not already auto-downloaded), use `download_click` on it.
6. If a CAPTCHA or human verification appears (`has_captcha: true`), use `ask_human`.

Rules:
- Never guess element IDs; only use IDs present in `elements`.
- Keep `thought` concise (1-2 sentences).
"""


class YouTubeDownloadAgent:
    """Orchestrates the Thought -> Action -> Observation loop."""

    def __init__(
        self,
        log_fn: Callable[[str], None] = print,
        hitl_callback: Optional[Callable[[str], None]] = None,
    ):
        if not GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not set. Please set it in your environment or .env file.")

        self.client = genai.Client(api_key=GEMINI_API_KEY)
        self.log = log_fn
        self.hitl_callback = hitl_callback or self._default_cli_hitl
        self.browser = BrowserController(log_fn=self.log)

    @staticmethod
    def _default_cli_hitl(message: str) -> None:
        """Default terminal pause for Human-in-the-Loop CAPTCHA resolution."""
        input(f"\n[HITL PAUSE] {message}\nResolve it in the browser, then press ENTER to resume...")

    def _plan_next_action(
        self,
        youtube_url: str,
        page_state: dict,
        history: list[str],
        media_format: str = "mp3",
        quality: str = "320kbps",
    ) -> AgentAction:
        """Ask Gemini to decide the next action based on the simplified DOM state."""
        prompt = (
            f"Target YouTube URL: {youtube_url}\n"
            f"Requested Format: {media_format.upper()} | Requested Quality: {quality}\n"
            f"Recent History: {history[-5:]}\n"
            f"Current Page State:\n{json.dumps(page_state, indent=2)}"
        )

        last_err: Optional[Exception] = None
        for attempt in range(1, 5):
            try:
                response = self.client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=AgentAction,
                        temperature=0.1,
                    ),
                )
                return AgentAction.model_validate_json(response.text)
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                if ("503" in err_str or "429" in err_str or "UNAVAILABLE" in err_str or "json" in err_str.lower() or "validation" in err_str.lower()) and attempt < 4:
                    wait_sec = attempt * 2
                    self.log(f"[Gemini] Temporary error ({attempt}/4). Retrying in {wait_sec}s...")
                    time.sleep(wait_sec)
                    continue
                raise

        assert last_err is not None
        raise last_err

    def run(
        self,
        youtube_url: str,
        target_website: str = TARGET_WEBSITE_URL,
        media_format: str = "mp3",
        quality: str = "320kbps",
    ) -> Optional[str]:
        """Execute the agent loop and return the saved file path on success."""
        history: list[str] = []
        saved_file: Optional[str] = None

        try:
            self.browser.start(target_website)

            for step in range(1, MAX_STEPS + 1):
                if self.browser._active_downloads > 0:
                    self.log("[Download] Download in progress, waiting for completion...")
                    self.browser.wait_for_downloads(timeout_sec=90)
                if self.browser.last_downloaded_file:
                    saved_file = str(self.browser.last_downloaded_file)
                    self.log(f"[Success] Captured download: {saved_file}")
                    break

                self.log(f"\n--- Step {step}/{MAX_STEPS} ---")
                page_state = self.browser.get_page_state()

                # Proactive HITL check if CAPTCHA is detected
                if page_state.get("has_captcha"):
                    self.log("[HITL] CAPTCHA or verification detected on page!")
                    self.hitl_callback("CAPTCHA detected. Please solve it in the browser.")
                    page_state = self.browser.get_page_state()

                decision = self._plan_next_action(
                    youtube_url, page_state, history, media_format=media_format, quality=quality
                )
                self.log(f"[Thought] {decision.thought}")
                self.log(f"[Action]  {decision.action} (element_id={decision.element_id})")

                try:
                    if decision.action == "type" and decision.element_id is not None:
                        obs = self.browser.type_text(decision.element_id, decision.text or youtube_url)
                    elif decision.action == "click" and decision.element_id is not None:
                        obs = self.browser.click_element(decision.element_id)
                    elif decision.action == "select" and decision.element_id is not None:
                        obs = self.browser.select_option(decision.element_id, decision.text or "")
                    elif decision.action == "download_click" and decision.element_id is not None:
                        path = self.browser.click_and_download(decision.element_id)
                        saved_file = str(path)
                        obs = f"Downloaded successfully to: {saved_file}"
                        self.log(f"[Observation] {obs}")
                        break
                    elif decision.action == "wait":
                        obs = self.browser.wait_seconds(5)
                    elif decision.action == "ask_human":
                        self.hitl_callback(decision.text or "Manual intervention requested.")
                        obs = "Human resolved the prompt."
                    elif decision.action == "done":
                        obs = decision.text or "Agent marked task as done."
                        self.log(f"[Observation] {obs}")
                        self.browser.wait_for_downloads(timeout_sec=30)
                        if self.browser.last_downloaded_file:
                            saved_file = str(self.browser.last_downloaded_file)
                        break
                    else:
                        obs = "Invalid action or missing element_id; retrying."
                except Exception as exc:
                    obs = f"Action failed ({exc}); waiting 2s before retry."
                    self.browser.wait_seconds(2)

                self.log(f"[Observation] {obs}")
                history.append(f"Step {step}: {decision.action}({decision.element_id}) -> {obs}")

                # Check if a download was captured automatically (e.g. after clicking Convert)
                if self.browser.last_downloaded_file:
                    saved_file = str(self.browser.last_downloaded_file)
                    self.log(f"[Success] Captured download: {saved_file}")
                    break

            return saved_file or (str(self.browser.last_downloaded_file) if self.browser.last_downloaded_file else None)
        finally:
            self.browser.close()
