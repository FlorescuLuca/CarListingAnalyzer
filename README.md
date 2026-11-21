# Car Listing Analyzer

A Python command-line project that collects used-car listings from Autovit.ro, stores listing data locally, and trains a model to estimate a car's price from its specifications. Autovit.ro is the project's only data source because its listing fields are structured consistently, making the collected data more suitable for analysis and modeling.

## What it does

- Discovers listing URLs, either across the available pages or by checking newest listings first.
- Scrapes listing details including make, model, year, price, mileage, fuel, transmission, engine capacity, and power.
- Saves valid listings and tracks pending, completed, and failed URLs so scraping can be resumed.
- Trains and evaluates a CatBoost regression model, then estimates prices for manually entered vehicle specifications.

Prices are stored in euros. Listings priced in RON are converted using the fixed rate configured in `config.py`.

## Requirements

- Python 3.10 or newer
- Internet access to retrieve public listing pages

## Setup

```bash
git clone <repository-url>
cd scraper-project
python -m venv .venv
```

Activate the virtual environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Usage

Run commands from the project directory with `python main.py <command>`.

### Collect listings

```bash
# Discover listings across pages
python main.py discover-all

# Discover newly posted listings, stopping when known listings are reached
python main.py discover-new

# Scrape the pending URLs and save valid listings
python main.py scrape-pending
```

The scraper stores its working files under `data/`. Discovery and scraping are separate steps, so you can discover links first and scrape them later. Scraping proceeds in batches; batch size and request timeout are set in `config.py`.

### Train and use the price model

After collecting enough listings with usable dates and prices:

```bash
# Train and evaluate a model on a chronological train/test split
python main.py test-model

# Train on all eligible saved listings and write the model file
python main.py save-model

# Enter vehicle specifications interactively and get a price estimate
python main.py predict-listings
```

The model uses make, model, year, mileage, fuel, transmission, engine capacity, and power. `test-model` trains on the earliest 80% of eligible listings by listing date and reports mean absolute error against a median-price baseline. `predict-listings` expects a model saved by `save-model`.

## Local data files

The project uses these local files for listing data, crawl state, and the trained price model:

| File | Purpose |
| --- | --- |
| `cars.json` | Scraped car records used for analysis and model training |
| `new_links.json` | Pending listing URLs |
| `used_links.json` | Successfully scraped listing URLs |
| `checkpoint.json` | URLs collected during a crawl |
| `failed_links.json` | URLs that could not be scraped successfully |
| `car_price_model.cbm` | Trained price model used to estimate car prices |

The scraper does not include a frontend; it is operated from the command line.

## Notes

- The scraper depends on Autovit.ro's page structure and may need updates if the site changes.
- The price estimate is a data-driven estimate based on the collected listings, not a valuation or offer. Its accuracy depends on the size, quality, and recency of the collected data.
- Use the scraper considerately and follow the source site's terms and applicable rules when collecting data.
