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
RAW_DIR = "data/raw"
CLEAN_DIR = "data/clean"
IMAGE_DIR = "data/images"

for d in [LOG_DIR, RAW_DIR, CLEAN_DIR, IMAGE_DIR]:
    os.makedirs(d, exist_ok=True)

log_filename = os.path.join(LOG_DIR, f"scraper_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filename, mode="w", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

# # Target URLs (news articles only)
# NEWS_URLS = [
#     "https://eluv.io/about/news/eluvio-scores-major-wins-ahead-of-ibc2025",
#     "https://eluv.io/about/news/eluvio-unveils-live-broadcast-distribution-ibc-2025",
#     "https://eluv.io/about/news/eluvio-wins-2025-nab-show-product-of-the-year-award",
#     "https://eluv.io/about/news/eluvio-announces-content-fabric-bangkok-release",
#     "https://eluv.io/about/news/imagn-ai-superbowl-2025",
#     "https://eluv.io/about/news/imagn-images-and-eluvio-partner-to-build-next-generation-ai-editing-workflow",
#     "https://eluv.io/about/news/epcr-partners-with-eluvio-to-super-charge-epcr-tv",
#     "https://eluv.io/about/news/eluvio-wins-csi-and-tvbeurope-best-of-show-awards-at-ibc-2024",
#     "https://eluv.io/about/news/2024-09-09-eluvio-launches-european-business-expansion-and-full-stack-solution",
#     "https://eluv.io/about/news/2024-09-05-bedrock-and-eluvio-announce-strategic-partnership",
#     "https://eluv.io/about/news/2024-09-03-eluvio-releases-next-gen-content-fabric-casablanca",
#     "https://eluv.io/about/news/2024-07-18-seicon-grand-prize",
#     "https://eluv.io/about/news/2024-04-24-eluvio-wins-2024-nab-show-product-of-the-year-award",
#     "https://eluv.io/about/news/2024-04-11-nagra-and-eluvio-extend-collaboration-with-industry-first-integration",
#     "https://eluv.io/about/news/2024-04-09-eluvio-unveils-next-gen-content-fabric-and-new-applications",
#     "https://eluv.io/about/news/2024-03-28-attention-seekers-selects-eluvio-for-next-gen-keystream",
#     "https://eluv.io/about/news/2023-09-20-2023-eluvio-best-of-show-ibc-2023",
#     "https://eluv.io/about/news/2023-09-11-eluvio-demonstrates-new-live-streaming",
#     "https://eluv.io/about/news/2023-09-06-nagra-and-eluvio-integration",
#     "https://eluv.io/about/news/2023-04-13-telstra-eluvio-unveil",
#     "https://eluv.io/about/news/2023-04-11-eluvio-introduces-direct-sell-through-and-streaming",
#     "https://eluv.io/about/news/2022-8-31-cannonball-run-documentary",
#     "https://eluv.io/about/news/2022-8-31-dolly-parton-sxsw-performance",
#     "https://eluv.io/about/news/2022-01-05-liquid-media-sundance",
#     "https://eluv.io/about/news/2021-08-23-rita-ora-performance-eiffel-tower",
#     "https://eluv.io/about/news/2021-08-05-fox-corporation-invests-in-eluvio",
#     "https://eluv.io/about/news/2021-03-18-eluvio-live-ticketing-platform"
# ]


NEWS_URLS = ["https://www.telstrainternational.com/en/news-research/case-studies/telstra-eluvio-uefa-euro-2024-radio-international-sound-streaming-service"]
# # Helpers
# async def save_image(session, img_url, referer_url):
#     """Download and save image from a given URL."""
#     try:
#         async with session.get(img_url, headers={"Referer": referer_url}, timeout=15) as resp:
#             if resp.status == 200:
#                 fname = hashlib.md5(img_url.encode()).hexdigest()
#                 ext = os.path.splitext(urlparse(img_url).path)[1] or ".jpg"
#                 img_path = os.path.join(IMAGE_DIR, f"{fname}{ext}")
#                 with open(img_path, "wb") as f:
#                     f.write(await resp.read())
#                 logging.info(f"[IMG] {img_url} -> {img_path}")
#     except Exception as e:
#         logging.warning(f"Error saving image {img_url}: {e}")

def clean_html(html, url):
    """Extract readable text using trafilatura, fallback to BeautifulSoup."""
    downloaded = trafilatura.extract(html, include_links=True, url=url)
    if downloaded:
        return downloaded
    soup = BeautifulSoup(html, "lxml")
    return soup.get_text("\n", strip=True)

# Scraper for a single article
async def scrape_article(url, context, session):
    logging.info(f"[SCRAPE] {url}")
    page = await context.new_page()
    try:
        await page.goto(url, timeout=20000, wait_until="domcontentloaded")
        await asyncio.sleep(3)  # let React hydrate
        html = await page.content()
    except Exception as e:
        logging.error(f"Error fetching {url}: {e}")
        await page.close()
        return
    await page.close()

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

    # # Save images
    # soup = BeautifulSoup(html, "lxml")
    # for img in soup.find_all("img", src=True):
    #     img_url = urljoin(url, img["src"])
    #     parsed = urlparse(img_url)
    #     if parsed.scheme in ("http", "https"):
    #         await save_image(session, img_url, url)

# Entrypoint
async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        async with aiohttp.ClientSession() as session:
            for url in NEWS_URLS:
                await scrape_article(url, context, session)
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
