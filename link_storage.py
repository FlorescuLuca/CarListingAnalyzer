import json
from pathlib import Path
from typing import Any

from config import (
    DATA_DIR,
    NEW_LINKS_FILE,
    USED_LINKS_FILE,
    CHECKPOINT_FILE,
    FAILED_LINKS_FILE,
)

new_file = NEW_LINKS_FILE
used_file = USED_LINKS_FILE
checkpoint_file = CHECKPOINT_FILE
failed_file = FAILED_LINKS_FILE


def write_json(path: Path, data: Any) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(sorted(data), file, indent=2)


def mark_completed_links(links: list[str]) -> None:
    """Mark successfully scraped links as completed."""
    if links:
        successful_links = set(links)

        if new_file.exists():
            with new_file.open("r", encoding="utf-8") as file:
                new_links = set(json.load(file))
        else:
            new_links = set()

        if used_file.exists():
            with used_file.open("r", encoding="utf-8") as file:
                used_links = set(json.load(file))
        else:
            used_links = set()

        new_links -= successful_links
        used_links |= successful_links

        new_links = list(new_links)
        used_links = list(used_links)

        write_json(new_file, new_links)
        write_json(used_file, used_links)

        print(f"Successfully updated {len(successful_links)} links")
    else:
        print("No links to update")


def add_pending_links(links: list[str]) -> None:
    if links:
        discovered_links = set(links)

        if new_file.exists():
            with new_file.open("r", encoding="utf-8") as file:
                new_links = set(json.load(file))
        else:
            new_links = set()

        if used_file.exists():
            with used_file.open("r", encoding="utf-8") as file:
                used_links = set(json.load(file))
        else:
            used_links = set()

        fresh_links = discovered_links - (new_links | used_links)
        new_links.update(fresh_links)
        new_links = list(new_links)

        write_json(new_file, new_links)
        write_json(checkpoint_file, [])

        print(f"Discovered {len(discovered_links)} links, added {len(fresh_links)} links")
        return


def save_crawl_checkpoint(links: set[str]) -> None:
    write_json(checkpoint_file, sorted(links))


def load_crawl_checkpoint() -> set[str]:
    if checkpoint_file.exists():
        with checkpoint_file.open("r", encoding="utf-8") as file:
            all_links = set(json.load(file))
    else:
        all_links = set()
    return all_links


def load_pending_links() -> list[str]:
    if new_file.exists():
        with new_file.open("r", encoding="utf-8") as file:
            new_links = json.load(file)
        return new_links
    print("No new links to read")
    return []


def find_uncrawled_links(links: list[str]) -> list[str]:
    discovered_links = set(links)
    new_links = set()
    used_links = set()

    if new_file.exists():
        with new_file.open("r", encoding="utf-8") as file:
            new_links = set(json.load(file))
    if used_file.exists():
        with used_file.open("r", encoding="utf-8") as file:
            used_links = set(json.load(file))

    known_links = new_links | used_links
    uncrawled_links = discovered_links - known_links

    return list(uncrawled_links)


def save_failed_links(links: list[str]) -> None:
    if failed_file.exists():
        with failed_file.open("r", encoding="utf-8") as file:
            failed_links = set(json.load(file))
    else:
        failed_links = set()
    if new_file.exists():
        with new_file.open("r", encoding="utf-8") as file:
            new_links = set(json.load(file))
    else:
        print("No new links")
        return
    for link in links:
        if link in new_links:
            new_links.remove(link)
            failed_links.add(link)
            print(f"Removed link {link}")
        else:
            print(f"Link not in new list {link}")

    write_json(new_file, new_links)
    write_json(failed_file, failed_links)
