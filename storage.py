from pathlib import Path
import json

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

json_file = DATA_DIR / "cars.json"

def store_data(cars):
    if cars:
        added_cars = 0

        if json_file.exists():
            with json_file.open("r", encoding="utf-8") as file:
                existing_cars = json.load(file)
        else:
            existing_cars = []

        existing_urls = {car["url"] for car in existing_cars}

        for car in cars:
            if car["url"] not in existing_urls:
                existing_cars.append(car)
                existing_urls.add(car["url"])
                added_cars += 1

        with json_file.open("w", encoding="utf-8") as file:
            json.dump(existing_cars, file, indent = 4)

        print(f"Saved {added_cars} new cars. Total: {len(existing_cars)}")
        return
        
    else:
        print("No cars to dump")
        return