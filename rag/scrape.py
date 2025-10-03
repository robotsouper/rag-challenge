import os
import hashlib
import asyncio
from urllib.parse import urljoin, urlparse
import aiohttp

from bs4 import BeautifulSoup
import trafilatura
from playwright.async_api import async_playwright
import logging
from datetime import datetime


# Config
LOG_DIR = "logs"
BASE_URL = "https://eluv.io/"
DOMAIN = "eluv.io"
RAW_DIR = "data/raw"
CLEAN_DIR = "data/clean"
IMAGE_DIR = "data/images"
PDF_FILE = "data/pdf/pdf_links.txt"

for d in [LOG_DIR, RAW_DIR, CLEAN_DIR, IMAGE_DIR, os.path.dirname(PDF_FILE)]:
    os.makedirs(d, exist_ok=True)

log_filename = os.path.join(LOG_DIR, f"crawler_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log")
visited = set()
pdf_seen = set()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filename, mode="w", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# Helpers
async def save_image(session, img_url, referer_url):
    """Download and save image from a given URL."""
    try:
        async with session.get(img_url, headers={"Referer": referer_url}, timeout=15) as resp:
            if resp.status == 200:
                fname = hashlib.md5(img_url.encode()).hexdigest()
                ext = os.path.splitext(urlparse(img_url).path)[1] or ".jpg"
                img_path = os.path.join(IMAGE_DIR, f"{fname}{ext}")
                with open(img_path, "wb") as f:
                    f.write(await resp.read())
                logging.info(f"[IMG] {img_url} -> {img_path}")
    except Exception as e:
        logging.warning(f"Error saving image {img_url}: {e}")

def save_pdf_link(url):
    if url not in pdf_seen:
        pdf_seen.add(url)
        with open(PDF_FILE, "a", encoding="utf-8") as f:
            f.write(url + "\n")
        logging.info(f"[PDF] {url}")

async def fetch_js(page, url):
    try:
        await page.goto(url, timeout=20000, wait_until="domcontentloaded")

        # extra wait for React to hydrate
        await asyncio.sleep(3)

        # specifically wait for article content
        try:
            await page.wait_for_selector("h1, article, .news-article", timeout=15000)
        except:
            pass

        return await page.content()
    except Exception as e:
        logging.error(f"Error fetching {url}: {e}")
        return None

def clean_html(html, url):
    """Extract readable text using trafilatura, fallback to BeautifulSoup."""
    downloaded = trafilatura.extract(html, include_links=True, url=url)
    if downloaded:
        return downloaded
    soup = BeautifulSoup(html, "lxml")
    return soup.get_text("\n", strip=True)

# Main crawler
async def crawl(url, context, session, depth=0, max_depth=5):
    if url in visited or depth > max_depth:
        return
    visited.add(url)

    logging.info(f"[CRAWL] depth={depth} url={url}")

    # open a new tab
    page = await context.new_page()
    try:
        await page.goto(url, timeout=20000, wait_until="domcontentloaded")
        # wait for SPA to hydrate
        await asyncio.sleep(3)
        try:
            await page.wait_for_selector("body", timeout=8000)
        except:
            pass

        html = await page.content()
    except Exception as e:
        logging.error(f"Error fetching {url}: {e}")
        await page.close()
        return
    await page.close()

    if not html:
        return

    # Save raw HTML
    fname = hashlib.md5(url.encode()).hexdigest()
    raw_path = os.path.join(RAW_DIR, f"{fname}.html")
    with open(raw_path, "w", encoding="utf-8") as f:
        f.write(html)

    # Save cleaned text
    text = clean_html(html, url)
    if text:
        clean_path = os.path.join(CLEAN_DIR, f"{fname}.txt")
        with open(clean_path, "w", encoding="utf-8") as f:
            f.write(f"URL: {url}\n\n{text}")
        logging.info(f"[TEXT] Saved {url}")

    # Save images (static DOM is enough for <img>)
    soup = BeautifulSoup(html, "lxml")
    for img in soup.find_all("img", src=True):
        img_url = urljoin(url, img["src"])
        parsed = urlparse(img_url)
        if parsed.scheme in ("http", "https"):
            await save_image(session, img_url, url)

    # Discover links from live DOM (React SPA)
    links = []
    try:
        page2 = await context.new_page()
        await page2.goto(url, timeout=20000, wait_until="domcontentloaded")
        await asyncio.sleep(2)
        links = await page2.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        await page2.close()
    except Exception as e:
        logging.warning(f"Could not extract links at {url}: {e}")
    for link in links:
        link = urljoin(url, link)
        parsed = urlparse(link)

        if parsed.scheme not in ("http", "https"):
            continue
        # allow eluv.io and its subdomains
        if DOMAIN not in parsed.netloc:
            continue

        if link.lower().endswith(".pdf"):
            save_pdf_link(link)   # dedup handled by pdf_seen
            continue

        await crawl(link, context, session, depth + 1, max_depth)

# Entrypoint
async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        async with aiohttp.ClientSession() as session:
            await crawl(BASE_URL, context, session, depth=0, max_depth=5)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
