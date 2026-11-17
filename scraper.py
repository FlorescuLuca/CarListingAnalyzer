import re
import time
import unicodedata
from datetime import date, datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT_SECONDS, RON_PER_EUR, USER_AGENT
from models import Car

ROMANIAN_MONTHS = {
    "ianuarie": "01",
    "februarie": "02",
    "martie": "03",
    "aprilie": "04",
    "mai": "05",
    "iunie": "06",
    "iulie": "07",
    "august": "08",
    "septembrie": "09",
    "octombrie": "10",
    "noiembrie": "11",
    "decembrie": "12",
}


def clean_date(text: str) -> str:
    parts = text.split()

    if len(parts) < 3:
        raise ValueError(f"Unexpected date format: {text!r}")

    day_text, month_text, year_text = parts[:3]
    month = ROMANIAN_MONTHS.get(month_text.casefold())
    if month is None:
        raise ValueError(f"Unknown Romanian month: {month_text!r}")

    return date(int(year_text), int(month), int(day_text)).strftime("%d-%m-%Y")


def normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_integer(text: str) -> Optional[int]:
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else None


def extract_engine_capacity(text: str) -> Optional[int]:
    text = re.sub(r"\s", "", text).strip()
    match = re.search(r"\d+", text)  # Capacity appears as xxxx cm3.
    return int(match.group()) if match else None  # Avoid including the 3 in cm3.


def is_valid_car(car: Car) -> bool:
    required = ("url", "make", "model", "year", "price")
    return all(getattr(car, field) is not None for field in required)


def fetch_page(session: requests.Session, url: str) -> BeautifulSoup:
    response = session.get(
        url,
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    return soup


def parse_listing(url: str, soup: BeautifulSoup) -> Car:
    car = Car(
        url=url,
        first_seen=datetime.now().strftime("%d-%m-%Y"),
        listing_date=None,
        make=None,
        model=None,
        year=None,
        price=None,
        mileage=None,
        fuel=None,
        transmission=None,
        engine_capacity=None,
        power=None,
    )

    # Find make, model, and year.
    for feature in ["make", "model", "year"]:
        item = soup.select_one(f'[data-testid="{feature}"]')

        if item is None:
            continue

        paragraphs = item.find_all("p")

        if len(paragraphs) < 2:
            continue

        value = normalize_text(clean_text(paragraphs[1].get_text(strip=True)))

        if feature == "year":
            setattr(car, feature, extract_integer(value))
        else:
            setattr(car, feature, value)

    # Find price.
    price_element = soup.select_one(".offer-price__number")
    if price_element:
        price = extract_integer(clean_text(price_element.get_text(strip=True)))
        currency = soup.select_one(".offer-price__currency")
        currency_text = currency.get_text(strip=True) if currency else ""

        if currency_text != "RON" and currency_text != "EUR":
            price = None
        if currency_text == "RON" and price is not None:
            price = price / RON_PER_EUR

        car.price = price

    # Find listing date.
    date_element = soup.select_one("p.ooa-18oj254")

    if date_element:
        car.listing_date = clean_date(
            clean_text(date_element.get_text(strip=True))
        )

    # Find vehicle details.
    label_map = {
        "km": "mileage",
        "combustibil": "fuel",
        "cutie de viteze": "transmission",
        "capacitate cilindrica": "engine_capacity",
        "putere": "power"
    }

    details = soup.select('[data-testid="detail"]')

    if details:
        for item in details:
            feature = item.find_all("p")

            if len(feature) < 2:
                continue

            value = normalize_text(clean_text(feature[0].get_text(strip=True)))
            label = normalize_text(clean_text(feature[1].get_text(strip=True)))
            key = label_map.get(label.casefold())

            if key is None:
                continue

            if key in ["mileage", "power"]:
                setattr(car, key, extract_integer(value))
            elif key == "engine_capacity":
                setattr(car, key, extract_engine_capacity(value))
            else:
                setattr(car, key, value)

    return car


def scrape(session: requests.Session, url: str) -> Car:
    html = fetch_page(session, url)
    car = parse_listing(url, html)

    return car


def scrape_links(
    session: requests.Session, links: list[str]
) -> tuple[list[Car], list[str], float]:
    start = time.perf_counter()

    cars = []
    failed_links = []
    total = len(links)
    current = 0

    for link in links:
        if link:
            current += 1
            print(f"Scraping {link}")
            print(f"Link {current}/{total}")
            try:
                car = scrape(session, link)
            except (requests.exceptions.RequestException, ValueError, TypeError) as error:
                print(f"Request failed for {link}: {error}")
                failed_links.append(link)
                continue

            if is_valid_car(car):
                cars.append(car)
            else:
                failed_links.append(link)

        else:
            print(f"Invalid link {link}")
            continue

    end = time.perf_counter()

    elapsed = end - start

    return cars, failed_links, elapsed
