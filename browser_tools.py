"""
browser_tools.py - Playwright browser controller with dynamic DOM extraction,
pop-up/ad-tab blocking, download capture, and HITL support.
"""

from pathlib import Path
from typing import Callable, Optional
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page, Download

from config import (
    DOWNLOAD_FOLDER,
    DOWNLOAD_TIMEOUT_MS,
    HEADLESS,
    PAGE_LOAD_TIMEOUT_MS,
    sanitize_filename,
)


class BrowserController:
    """Manages a visible Chromium instance and exposes high-level AI agent tools."""

    def __init__(self, log_fn: Callable[[str], None] = print):
        self.log = log_fn
        self._playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.last_downloaded_file: Optional[Path] = None
        self._active_downloads: int = 0

    def start(self, target_url: str) -> None:
        """Launch Chromium, configure pop-up blocker & download listener, and navigate to target_url."""
        self.log(f"[Browser] Launching Chromium (headless={HEADLESS})...")
        self.last_downloaded_file = None
        self._active_downloads = 0
        self._playwright = sync_playwright().start()
        self.browser = self._playwright.chromium.launch(headless=HEADLESS)
        self.context = self.browser.new_context(accept_downloads=True)
        self.page = self.context.new_page()
        self.page.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)

        # Automatically close unexpected pop-up tabs / ad redirects
        self.context.on("page", self._handle_new_tab)
        # Capture downloads triggered automatically by any click (e.g. Convert button)
        self.page.on("download", self._handle_download)

        self.log(f"[Browser] Navigating to {target_url}")
        self.page.goto(target_url, wait_until="domcontentloaded")
        self.page.wait_for_timeout(1500)

    def _handle_download(self, download: Download) -> None:
        """Save any browser download to DOWNLOAD_FOLDER with a clean filename."""
        self._active_downloads += 1
        try:
            clean_name = sanitize_filename(download.suggested_filename)
            save_path = DOWNLOAD_FOLDER / clean_name
            download.save_as(str(save_path))
            self.last_downloaded_file = save_path
            self.log(f"[Download] Saved file: {save_path}")
        except Exception as exc:
            self.log(f"[Download] Failed to save download: {exc}")
        finally:
            self._active_downloads = max(0, self._active_downloads - 1)

    def wait_for_downloads(self, timeout_sec: int = 30) -> None:
        """Wait for any in-flight or newly triggered downloads to finish saving."""
        if not self.page:
            return
        waited_ms = 0
        # Give the page a brief moment to fire the download event if just triggered
        if self._active_downloads == 0 and not self.last_downloaded_file:
            self.page.wait_for_timeout(3000)
            waited_ms += 3000
        while self._active_downloads > 0 and waited_ms < timeout_sec * 1000:
            self.page.wait_for_timeout(500)
            waited_ms += 500

    def _handle_new_tab(self, new_page: Page) -> None:
        """Close any unexpected pop-up or ad tab opened after clicking a button."""
        if new_page != self.page:
            try:
                url = new_page.url
                self.log(f"[Pop-up Blocker] Closed unexpected tab: {url or 'about:blank'}")
                new_page.close()
            except Exception:
                pass

    def close(self) -> None:
        """Cleanly shut down browser and Playwright."""
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        self.log("[Browser] Closed.")

    def get_page_state(self) -> dict:
        """
        Extract a simplified representation of interactive DOM elements
        so the LLM can reason dynamically without hardcoded CSS selectors.
        Injects `data-ai-id` attributes onto visible interactive elements.
        """
        assert self.page is not None, "Browser not started"

        js_script = """
        () => {
            document.querySelectorAll('[data-ai-id]').forEach(e => e.removeAttribute('data-ai-id'));
            const selectors = 'input, button, a, select, [role="button"], [role="combobox"], [role="option"], [type="submit"], .select-selected, .select-items div, [id$="-select-display"], [class*="-select-options"]';
            const nodes = Array.from(document.querySelectorAll(selectors));
            const elements = [];
            let idx = 0;

            for (const el of nodes) {
                const rect = el.getBoundingClientRect();
                const isVis = typeof el.checkVisibility === 'function'
                    ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })
                    : true;
                const style = window.getComputedStyle(el);
                const visible = isVis && rect.width > 0 && rect.height > 0 &&
                                style.visibility !== 'hidden' && style.display !== 'none';
                if (!visible) continue;

                el.setAttribute('data-ai-id', String(idx));
                const tag = el.tagName.toLowerCase();
                const type = el.getAttribute('type') || '';
                const text = (el.innerText || el.value || el.getAttribute('placeholder') || el.getAttribute('aria-label') || '').trim().slice(0, 80);
                const href = el.getAttribute('href') || '';

                elements.push({
                    id: idx,
                    tag: tag,
                    type: type,
                    text: text,
                    href: href.slice(0, 80)
                });
                idx++;
                if (idx >= 50) break; // Keep prompt compact
            }

            const bodyText = (document.body.innerText || '').trim().slice(0, 600);
            const hasCaptcha = /captcha|verify you are human|cloudflare|turnstile|recaptcha/i.test(bodyText) ||
                               Boolean(document.querySelector('iframe[src*="captcha"], iframe[src*="turnstile"], iframe[src*="recaptcha"]'));

            return {
                url: window.location.href,
                title: document.title,
                has_captcha: hasCaptcha,
                body_snippet: bodyText,
                elements: elements
            };
        }
        """
        return self.page.evaluate(js_script)

    def type_text(self, element_id: int, text: str) -> str:
        """Fill text into the element identified by data-ai-id."""
        assert self.page is not None
        locator = self.page.locator(f'[data-ai-id="{element_id}"]').first
        locator.click(timeout=5000)
        locator.fill(text, timeout=5000)
        return f"Typed text into element [{element_id}]."

    def click_element(self, element_id: int) -> str:
        """Click the element identified by data-ai-id."""
        assert self.page is not None
        locator = self.page.locator(f'[data-ai-id="{element_id}"]').first
        locator.click(timeout=5000)
        self.page.wait_for_timeout(1500)
        return f"Clicked element [{element_id}]."

    def select_option(self, element_id: int, option_text: str) -> str:
        """Select an option in a native <select> element by matching label or value."""
        assert self.page is not None
        locator = self.page.locator(f'[data-ai-id="{element_id}"]').first
        # Find the closest matching option text/value inside the <select>
        matched_value = locator.evaluate(
            """(sel, target) => {
                const t = target.toLowerCase().replace('kbps', 'k').trim();
                const opts = Array.from(sel.options);
                const exact = opts.find(o => o.text.trim().toLowerCase() === t || o.value.trim().toLowerCase() === t);
                if (exact) return exact.value;
                const partial = opts.find(o => o.text.trim().toLowerCase().includes(t) || t.includes(o.text.trim().toLowerCase()));
                return partial ? partial.value : null;
            }""",
            option_text,
        )
        if matched_value is not None:
            locator.select_option(value=matched_value, timeout=5000)
        else:
            locator.select_option(label=option_text, timeout=5000)
        self.page.wait_for_timeout(800)
        return f"Selected '{option_text}' in element [{element_id}]."

    def click_and_download(self, element_id: int) -> Path:
        """Click a download trigger and capture the resulting file via expect_download()."""
        assert self.page is not None
        locator = self.page.locator(f'[data-ai-id="{element_id}"]').first

        with self.page.expect_download(timeout=DOWNLOAD_TIMEOUT_MS) as download_info:
            locator.click(timeout=5000)

        download: Download = download_info.value
        clean_name = sanitize_filename(download.suggested_filename)
        save_path = DOWNLOAD_FOLDER / clean_name
        download.save_as(str(save_path))
        return save_path

    def wait_seconds(self, seconds: int = 3) -> str:
        """Wait for slow-loading conversions or page transitions."""
        assert self.page is not None
        self.page.wait_for_timeout(seconds * 1000)
        return f"Waited {seconds} seconds."
