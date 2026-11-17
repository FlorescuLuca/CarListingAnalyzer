import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
from link_storage import save_crawl_checkpoint, load_crawl_checkpoint, find_uncrawled_links
from config import USER_AGENT, REQUEST_TIMEOUT_SECONDS


def crawl(session: requests.Session, url: str) -> list[str]:
    response = session.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    page_url = url

    soup = BeautifulSoup(response.text, "html.parser")
    links = []

    for item in soup.select("a[href]"):
        href = item.get("href")
        if not href:
            continue

        link = urljoin(page_url, href)
        parsed = urlparse(link)

        if parsed.hostname == "www.autovit.ro" and parsed.path.startswith("/autoturisme/anunt"):
            links.append(link)

    return links


def crawl_new_pages(session: requests.Session) -> list[str]:
    STARTING_URL = "https://www.autovit.ro/autoturisme"
    FILTER = "&search%5Border%5D=created_at_first%3Adesc"
    all_links = load_crawl_checkpoint()

    page_number = 1

    while True:
        url = f"{STARTING_URL}?page={page_number}{FILTER}"
        print(f"Crawling page number #{page_number}{FILTER}")

        links = crawl(session, url)

        if not links:
            print("No listings found")
            break

        uncrawled_links = find_uncrawled_links(links)

        if not uncrawled_links:
            print("No more new listing links found")
            break

        all_links.update(find_uncrawled_links(links))
        save_crawl_checkpoint(all_links)

        page_number += 1

    print(f"Found {len(all_links)} links")
    return sorted(all_links)


def crawl_all_pages(session: requests.Session) -> list[str]:
    STARTING_URL = "https://www.autovit.ro/autoturisme"
    all_links = load_crawl_checkpoint()

    page_number = 1

    while True:
        url = f"{STARTING_URL}?page={page_number}"
        print(f"Crawling page number #{page_number}")

        links = crawl(session, url)

        if not links:
            print("No listings found")
            break

        all_links.update(find_uncrawled_links(links))
        save_crawl_checkpoint(all_links)

        page_number += 1

    print(f"Found {len(all_links)} links")
    return sorted(all_links)
