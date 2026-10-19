from pathlib import Path
import json

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

new_file = DATA_DIR / "new_links.json"
used_file = DATA_DIR / "used_links.json"

def update_links(links:list[str]): # scrape_links should only output succesfully scraped cars
    if links:
        successful_links = set(links)

        if new_file.exists():
            with new_file.open("r", encoding="utf-8") as file:
                new_links = json.load(file)
        else:
            new_links = []

        if used_file.exists():
            with used_file.open("r", encoding="utf-8") as file:
                used_links = json.load(file)
        else:
            used_links = []

        new_links = set(new_links)
        used_links = set(used_links)

        new_links -= successful_links
        used_links |= successful_links

        new_links = list(new_links)
        used_links = list(used_links)
        
        with new_file.open("w", encoding="utf-8") as file:
            json.dump(new_links, file, indent=2)

        with used_file.open("w", encoding="utf-8") as file:
            json.dump(used_links, file, indent=2)

        print(f"Successfully updated {len(successful_links)} links")
        return
    else:
        print("No links to update")
        return