import requests
import re
from bs4 import BeautifulSoup

def clean_text(text : str):
    return re.sub(r"\s+", "", text).strip()

def extract_integer(text : str):
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else None

def extract_engine_capacity(text : str):
    match = re.search(r"\d+", text)                 #engine capacity is written as xxxx cm3
    return int(match.group()) if match else None    #so extract_integer would keep the 3

def scrape(url : str):

    response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout= 15)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    car = {
        "url": url,
        "make": None,
        "model": None,
        "year": None,
        "price": None,
        "mileage": None,
        "fuel": None,
        "transmission": None,
        "engine_capacity": None,
        "power": None,
    }

    #find make, model and year
    for feature in ['make','model','year']:
        item = soup.select_one(f'[data-testid="{feature}"]')

        if item is None:
            continue

        paragraphs = item.find_all("p")

        if len(paragraphs) < 2:
            continue

        value = clean_text(paragraphs[1].get_text(strip=True))

        if feature == 'year':
            car[feature] = extract_integer(value)
        else:
            car[feature] = value

    #find price
    price = soup.select_one(".offer-price__number")

    if price:
        car["price"] = extract_integer(clean_text(price.get_text(strip=True)))

    #find vehicle details
    label_map = {
        "km": "mileage",
        "combustibil": "fuel",
        "cutiedeviteze": "transmission",
        "capacitatecilindrica": "engine_capacity",
        "putere": "power"
    }

    details = soup.select('[data-testid="detail"]')

    if details:
        for item in details:
            feature = item.find_all("p")

            if len(feature) < 2:
                continue
        
            value = clean_text(feature[0].get_text(strip=True))
            label = clean_text(feature[1].get_text(strip=True))
            key = label_map.get(label.casefold())

            if key is None:
                continue

            if key in ['mileage', 'power']:
                car[key] = extract_integer(value)
            elif key == 'engine_capacity':
                car[key] = extract_engine_capacity(value)
            else:
                car[key] = value

    return car
                
def scrape_links(links:list[str]):
    cars = []  ## add error for removed listing

    for link in links:
        if link:
            print(f"Scraping {link}")

            try:
                car = scrape(link)
            except requests.exceptions.RequestException as error:
                print(f"Request failed for {link}: {error}")
                continue

            cars.append(car)
            print(f"Successfully scraped {link}")
            
        else:
            print("Invalid link")
            continue

    return cars

