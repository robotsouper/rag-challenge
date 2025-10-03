import os
import hashlib
import asyncio
from urllib.parse import urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
import logging
from datetime import datetime

# Configuration
IMAGE_DIR = "data/images"
RAW_DIR = "data/raw"
CLEAN_DIR = "data/clean"

for d in [IMAGE_DIR, RAW_DIR, CLEAN_DIR]:
    os.makedirs(d, exist_ok=True)

log_filename = os.path.join("logs", f"scrape_epcr_tv_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log")
os.makedirs(os.path.dirname(log_filename), exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filename, mode="w", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

CASE_URL = "https://eluv.io/case-studies/epcr-tv"

async def save_image(session, img_url, referer_url):
    """Download and save the image from img_url (absolute or relative)."""
    try:
        # Normalize to absolute URL
        abs_url = urljoin(referer_url, img_url)
        async with session.get(abs_url, headers={"Referer": referer_url}, timeout=15) as resp:
            if resp.status == 200:
                # Use hash of URL to name file (to avoid collisions)
                fname = hashlib.md5(abs_url.encode()).hexdigest()
                ext = os.path.splitext(urlparse(abs_url).path)[1] or ".jpg"
                img_path = os.path.join(IMAGE_DIR, f"{fname}{ext}")
                with open(img_path, "wb") as f:
                    f.write(await resp.read())
                logging.info(f"[IMG] {abs_url} -> {img_path}")
            else:
                logging.warning(f"Could not download image {abs_url}, status {resp.status}")
    except Exception as e:
        logging.error(f"Error saving image {img_url} (base {referer_url}): {e}")

async def scrape_case_epcr_tv():
    async with async_playwright() as pw, aiohttp.ClientSession() as session:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        # Go to the case study page
        try:
            await page.goto(CASE_URL, timeout=20000, wait_until="domcontentloaded")
        except Exception as e:
            logging.error(f"Error navigating to {CASE_URL}: {e}")
            await browser.close()
            return

        # Wait a bit for any dynamic content / hydration
        await asyncio.sleep(3)

        html = await page.content()
        await browser.close()

        # Save raw HTML
        raw_fname = hashlib.md5(CASE_URL.encode()).hexdigest()
        raw_path = os.path.join(RAW_DIR, f"{raw_fname}.html")
        with open(raw_path, "w", encoding="utf-8") as f:
            f.write(html)
        logging.info(f"[RAW] saved HTML of {CASE_URL} to {raw_path}")

        # Parse via BeautifulSoup to find images
        soup = BeautifulSoup(html, "lxml")
        # find all <img class="key-feature-card__banner">
        imgs = soup.find_all("img", class_="key-feature-card__banner", src=True)
        logging.info(f"Found {len(imgs)} banner images")

        # Download each
        for img in imgs:
            src = img["src"]
            await save_image(session, src, CASE_URL)

        # Optionally, you can extract cleaned text or other data if needed

if __name__ == "__main__":
    asyncio.run(scrape_case_epcr_tv())
