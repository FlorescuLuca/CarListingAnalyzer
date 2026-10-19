from pathlib import Path

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

links_file = DATA_DIR / "links.txt"
used_file = DATA_DIR / "used_links.txt"
db_file = DATA_DIR / "cars.db"

new_links = [
    "https://example.com/car/102",
    "https://example.com/car/103",
    "https://example.com/car/104",
]

if links_file.exists():
    with links_file.open("r", encoding="utf-8") as file:
        existing_links = file.read().splitlines()
else:
    existing_links = []

for url in new_links:
    if url not in existing_links:
        existing_links.append(url)

with links_file.open("w", encoding="utf-8") as file:
    for url in existing_links:
        file.write(url + "\n")