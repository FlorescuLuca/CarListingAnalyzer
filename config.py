from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"

CARS_FILE = DATA_DIR / "cars.json"
NEW_LINKS_FILE = DATA_DIR / "new_links.json"
USED_LINKS_FILE = DATA_DIR / "used_links.json"
CHECKPOINT_FILE = DATA_DIR / "checkpoint.json"
FAILED_LINKS_FILE = DATA_DIR / "failed_links.json"
MODEL_FILE = DATA_DIR / "car_price_model.cbm"

CHUNK_SIZE = 100
REQUEST_TIMEOUT_SECONDS = 15
USER_AGENT = "Mozilla/5.0"

RON_PER_EUR = 5.35
