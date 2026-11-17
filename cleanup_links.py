import json
from pathlib import Path

data_dir = Path(__file__).resolve().parent / "data"


def read_json(filename: str) -> list:
    with (data_dir / filename).open(encoding="utf-8") as file:
        return json.load(file)

pending = read_json("new_links.json")
used = set(read_json("used_links.json"))
cars = read_json("cars.json")
saved_car_urls = {car["url"] for car in cars}

seen = set()
cleaned = []

for url in pending:
    if url not in used and url not in saved_car_urls and url not in seen:
        cleaned.append(url)
        seen.add(url)

output = data_dir / "new_links.cleaned.json"
with output.open("w", encoding="utf-8") as file:
    json.dump(cleaned, file, indent=2)

print(f"Pending before: {len(pending)}")
print(f"Pending after:  {len(cleaned)}")
print(f"Removed:        {len(pending) - len(cleaned)}")
print(f"Review: {output}")
