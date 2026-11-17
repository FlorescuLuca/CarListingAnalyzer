import argparse
import requests

from pipeline import discover_all, discover_new, scrape_pending, predict_listings
from prediction_model import test_model, save_model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "discover-all",
            "discover-new",
            "scrape-pending",
            "test-model",
            "save-model",
            "predict-listings",
        ],
        help="Workflow to execute",
    )
    args = parser.parse_args()

    with requests.Session() as session:
        if args.command == "discover-all":
            discover_all(session)
        elif args.command == "discover-new":
            discover_new(session)
        elif args.command == "scrape-pending":
            scrape_pending(session)
        elif args.command == "test-model":
            test_model()
        elif args.command == "save-model":
            save_model()
        elif args.command == "predict-listings":
            predict_listings()


if __name__ == "__main__":
    main()
