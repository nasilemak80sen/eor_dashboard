""""Wake a sleeping Streamlit Community Cloud app and verify readiness.

Required environment variable:
    STREAMLIT_APP_URL=https://your-app.streamlit.app

For local use, install Playwright and its Chromium browser first:
    python -m pip install playwright
    python -m playwright install chromium
"""

from __future__ import annotations

import os
import re
import sys
from urllib.parse import urlsplit


WAKE_BUTTON_PATTERN = re.compile(
    r"yes,\\s*get this app back up", re.IGNORECASE
)
SLEEP_NOTICE_PATTERN = re.compile(
    r"this app has gone to sleep", re.IGNORECASE
)


def _streamlit_url() -> str:
    """Return a validated app URL from the environment."""
    url = os.environ.get("STREAMLIT_APP_URL", "").strip()
    if not url:
        raise RuntimeError(
            "STREAMLIT_APP_URL is not configured. Add it as a GitHub Actions "
            "repository secret, or set it locally before running this script."
        )

    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise RuntimeError(
            "STREAMLIT_APP_URL must be a complete http:// or https:// URL."
        )
    return url


def _load_playwright():
    """Import Playwright only after configuration has been validated."""
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run `python -m pip install playwright` "
            "and then `python -m playwright install chromium`."
        ) from exc

    return sync_playwright, PlaywrightTimeoutError


def main() -> None:
    streamlit_url = _streamlit_url()
    sync_playwright, PlaywrightTimeoutError = _load_playwright()

    try:
        timeout_seconds = int(
            os.environ.get("STREAMLIT_WAKE_TIMEOUT_SECONDS", "180")
        )
        if timeout_seconds <= 0:
            raise ValueError("timeout must be greater than zero")
        navigation_timeout_ms = max(30_000, timeout_seconds * 1_000)
    except ValueError as exc:
        raise RuntimeError(
            "STREAMLIT_WAKE_TIMEOUT_SECONDS must be a positive integer."
        ) from exc

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(
                viewport={"width": 1440, "height": 900},
            )
            page.set_default_navigation_timeout(navigation_timeout_ms)

            response = page.goto(
                streamlit_url,
                wait_until="domcontentloaded",
                timeout=navigation_timeout_ms,
            )
            if response is None:
                raise RuntimeError(
                    "The browser did not receive an HTTP response from the app URL."
                )
            if response.status >= 400:
                raise RuntimeError(
                    f"The app returned HTTP {response.status} ({response.status_text})."
                )

            wake_button = page.get_by_role(
                "button", name=WAKE_BUTTON_PATTERN
            ).first

            try:
                wake_button.wait_for(state="visible", timeout=15_000)
            except PlaywrightTimeoutError:
                pass

            if wake_button.is_visible():
                print("Sleep screen detected. Requesting Streamlit wake-up...")
                wake_button.click(timeout=15_000)
                wake_button.wait_for(
                    state="hidden", timeout=navigation_timeout_ms
                )
                print("Wake-up button disappeared.")
            else:
                sleep_notice = page.get_by_text(SLEEP_NOTICE_PATTERN).first
                if sleep_notice.count() and sleep_notice.is_visible():
                    raise RuntimeError(
                        "A Streamlit sleep screen is visible, but its expected "
                        "wake-up button was not found. The Cloud UI may have changed."
                    )
                print("No sleep screen detected. Checking the running app...")

            # Do not treat an HTTP 200 or a page title alone as proof that the
            # Streamlit application has rendered. Wait for its main view.
            app_view = page.locator('[data-testid="stAppViewContainer"]').first
            app_view.wait_for(
                state="visible", timeout=navigation_timeout_ms
            )

            if wake_button.is_visible():
                raise RuntimeError(
                    "The Streamlit wake-up screen is still visible after the click."
                )

            title = page.title().strip()
            if not title:
                raise RuntimeError(
                    "The Streamlit app view appeared, but the browser title is empty."
                )

            print(f"Streamlit app is responding. HTTP {response.status}.")
            print(f"Page title: {title}")

        finally:
            browser.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - print a useful CI failure message
        print(f"Wake-up check failed: {exc}", file=sys.stderr)
        sys.exit(1)
