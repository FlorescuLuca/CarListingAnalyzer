import requests

from config import CHUNK_SIZE
from crawler import crawl_all_pages, crawl_new_pages
from link_storage import (
    add_pending_links,
    load_pending_links,
    mark_completed_links,
    save_failed_links,
)
from models import Car
from prediction_model import load_model, predict_listing
from scraper import scrape_links
from storage import store_data


def print_time(seconds: float) -> None:
    if seconds / 3600 > 1:
        hrs = seconds / 3600
        mins = (hrs % 1) * 60
        print(f"Estimated: {int(hrs)} hrs,  {int(mins)} mins")
    elif seconds / 60 > 1:
        mins = seconds / 60
        print(f"Estimated: {int(mins)} mins")
    else:
        print(f"Estimated: {seconds} sec")


def split_into_chunks(items: list[str], chunk_size: int) -> list[list[str]]:
    return [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]


def discover_all(session: requests.Session) -> None:
    discovered_links = crawl_all_pages(session)
    add_pending_links(discovered_links)


def discover_new(session: requests.Session) -> None:
    discovered_links = crawl_new_pages(session)
    add_pending_links(discovered_links)


def scrape_pending(session: requests.Session) -> None:
    links = load_pending_links()
    batches = split_into_chunks(links, CHUNK_SIZE)

    total = len(batches)
    attempted = 0

    for batch_number, batch in enumerate(batches, start=1):
        if not batch:
            print("No links to scrape")
            return
        else:
            attempted += len(batch)

            cars, failed_links, time_elapsed = scrape_links(session, batch)
            save_failed_links(failed_links)

            estimated = time_elapsed * (total - batch_number)

            successful = len(cars)

            print(f"Batch {batch_number}/{total}")
            print(f"Attempted {attempted}/{len(links)} links")
            print(f"Valid listings in this batch: {successful}")
            print(f"{time_elapsed:.2f}s/Batch")
            print_time(estimated)

            store_data(cars)
            used_links = [car.url for car in cars]
            mark_completed_links(used_links)


def predict_listings() -> None:
    model = load_model()

    while True:
        car = Car(
            url="manual",
            first_seen="",
            listing_date=None,
            make=input("Make: ").strip(),
            model=input("Model: ").strip(),
            year=int(input("Year: ")),
            price=None,
            mileage=int(input("Mileage: ")),
            fuel=input("Fuel: ").strip(),
            transmission=input("Transmission: ").strip(),
            engine_capacity=int(input("Engine capacity (0 if electric): ")),
            power=int(input("Power: ")),
        )

        estimated_price = predict_listing(car, model)
        print(f"Estimated price: €{estimated_price:,.0f}")
        if input("Continue? (Y/n): ").strip().lower() == "n":
            break
