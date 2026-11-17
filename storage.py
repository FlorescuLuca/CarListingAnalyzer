import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from config import DATA_DIR, CARS_FILE
from models import Car

json_file = CARS_FILE


def write_json(path: Path, data: Any) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def store_data(cars: list[Car]) -> None:
    if cars:
        cars = [asdict(car) for car in cars]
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

        write_json(json_file, existing_cars)

        print(f"Saved {added_cars} new cars. Total: {len(existing_cars)}")
        return

    else:
        print("No cars to dump")
        return
