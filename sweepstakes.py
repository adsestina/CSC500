import asyncio
import logging
import os
import random
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from playwright.async_api import async_playwright, TimeoutError as PWTimeout

BASE_DIR = Path(__file__).parent
LOG_DIR  = BASE_DIR / "logs"
SS_DIR   = LOG_DIR / "screenshots"
LOG_FILE = LOG_DIR / "entries.log"

SITES = [
    {
        "name": "HGTV",
        "url":  "https://www.hgtv.com/sweepstakes/hgtv-smart-home/sweepstakes",
    },
    {
        "name": "FoodNetwork",
        "url":  "https://www.foodnetwork.com/sponsored/sweepstakes/hgtv-smart-home-sweepstakes",
    },
]

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

EMAIL_SELECTORS = [
    'input[type="email"]',
    'input[name*="email" i]',
    'input[id*="email" i]',
    'input[placeholder*="email" i]',
]

SUBMIT_SELECTORS = [
    'button[type="submit"]',
    'input[type="submit"]',
    'button:has-text("Enter")',
    'button:has-text("Submit")',
    'a:has-text("Enter Now")',
]

SUCCESS_SIGNALS = ["thank you", "entered", "confirmed", "success", "good luck"]


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    SS_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    logger = logging.getLogger("sweepstakes")
    logger.setLevel(logging.INFO)
    fh = logging.FileHandler(LOG_FILE)
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def mask_email(email: str) -> str:
    local, domain = email.split("@", 1)
    return local[:2] + "***@" + domain


async def find_first_visible(page_or_frame, selectors: list, label: str):
    """Return the first visible element matching any selector in the list."""
    for sel in selectors:
        try:
            el = page_or_frame.locator(sel).first
            if await el.is_visible(timeout=2000):
                return el
        except PWTimeout:
            continue
    raise RuntimeError(f"No visible {label} found. Tried: {selectors}")


async def try_in_frames(page, selectors: list, label: str):
    """Try find_first_visible on the main page, then on each child frame."""
    try:
        return await find_first_visible(page, selectors, label)
    except RuntimeError:
        pass
    for frame in page.frames[1:]:
        try:
            return await find_first_visible(frame, selectors, label)
        except RuntimeError:
            continue
    raise RuntimeError(
        f"No visible {label} found in page or any iframe. Tried: {selectors}"
    )


async def enter_sweepstakes(page, site: dict, email: str, logger: logging.Logger) -> bool:
    name   = site["name"]
    url    = site["url"]
    masked = mask_email(email)

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15_000)
        except PWTimeout:
            pass

        email_field = await try_in_frames(page, EMAIL_SELECTORS, "email input")
        await email_field.fill(email)

        submit_btn = await try_in_frames(page, SUBMIT_SELECTORS, "submit button")
        await submit_btn.click()

        try:
            await page.wait_for_load_state("networkidle", timeout=10_000)
        except PWTimeout:
            pass

        body_text = (await page.inner_text("body")).lower()
        if any(sig in body_text for sig in SUCCESS_SIGNALS):
            logger.info(f"SUCCESS    | {name:<12} | {masked}")
        else:
            logger.warning(f"UNCERTAIN  | {name:<12} | {masked} | no confirmation text detected")

        return True

    except Exception as exc:
        logger.error(f"FAILURE    | {name:<12} | {masked} | {exc}")
        ts      = datetime.now().strftime("%Y%m%d_%H%M%S")
        ss_path = SS_DIR / f"fail_{name}_{ts}.png"
        try:
            await page.screenshot(path=str(ss_path), full_page=True)
            logger.info(f"Screenshot saved: {ss_path}")
        except Exception as ss_exc:
            logger.warning(f"Screenshot failed: {ss_exc}")
        return False


async def run() -> None:
    logger = setup_logging()
    load_dotenv(BASE_DIR / ".env")

    emails = [
        os.environ["EMAIL_1"],
        os.environ["EMAIL_2"],
        os.environ["EMAIL_3"],
    ]

    logger.info(f"=== Daily run started | {len(emails)} emails x {len(SITES)} sites ===")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            user_agent=USER_AGENT,
            locale="en-US",
            timezone_id="America/New_York",
            viewport={"width": 1280, "height": 800},
        )

        for email in emails:
            for site in SITES:
                page = await context.new_page()
                await enter_sweepstakes(page, site, email, logger)
                await page.close()
                delay = random.uniform(2, 5)
                await asyncio.sleep(delay)

        await browser.close()

    logger.info("=== Daily run complete ===")


if __name__ == "__main__":
    asyncio.run(run())
