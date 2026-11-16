import json
from pathlib import Path

import pandas as pd
from catboost import CatBoostRegressor

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
CARS_FILE = DATA_DIR / "cars.json"
REVIEWS_FILE = DATA_DIR / "price_reviews.csv"

TEST_CUTOFF = pd.Timestamp("2026-10-27")  #something broke after scraping some new links
AUDIT_CUTOFF = pd.Timestamp("2026-10-25") #abandon this and make a model in pytorch

FEATURE = ["make", "model", "year", "mileage", "fuel", "transmission", "engine_capacity", "power"]
CATEGORICAL_FEATURES = ["make", "model", "fuel", "transmission"]

CANDIDATE_COLUMNS = [
    "url", "first_seen", "listing_date", "make", "model", "year",
    "price", "predicted_price", "absolute_error",
    "percentage_error", "review_source",
]
REVIEW_COLUMNS = [
    "price_quality", "deal_flag", "action",
    "corrected_price", "reason", "reviewed_at",
]
ALL_REVIEW_COLUMNS = CANDIDATE_COLUMNS + REVIEW_COLUMNS

MODEL_SETTINGS = {
    "iterations": 1000,
    "learning_rate": 0.07,
    "depth": 10,
    "loss_function": "MAE",
    "random_seed": 42,
    "allow_writing_files": False
}

SUSPICIOUS_PERCENT_ERROR = 50
SUSPICIOUS_ABSOLUTE_ERROR = 10000

def load_cars():
    with CARS_FILE.open("r", encoding="utf-8") as file:
        cars = json.load(file)

    df = pd.DataFrame(cars)
    df["listing_date"] = pd.to_datetime(
        df["listing_date"],
        format="%d-%m-%Y",
        errors="coerce",
    )

    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    
    invalid_rows = df[["listing_date", "price"]].isna().any(axis=1)
    if invalid_rows.any():
        print(f"Excluding {int(invalid_rows.sum())} rows missing date or price")
        df = df.loc[~invalid_rows].copy()

    return df

def load_reviews():
    if REVIEWS_FILE.exists():
        reviews = pd.read_csv(REVIEWS_FILE)
    else:
        reviews = pd.DataFrame(columns=ALL_REVIEW_COLUMNS)

    for column in ALL_REVIEW_COLUMNS:
        if column not in reviews:
            reviews[column] = ""

    reviews["action"] = reviews["action"].fillna("").str.strip().str.lower()
    reviews["corrected_price"] = pd.to_numeric(reviews["corrected_price"], errors="coerce")

    if reviews["url"].duplicated().any():
        reviews = reviews.drop_duplicates(subset="url")
        raise ValueError("price_reviews.csv contains duplicate urls")

    return reviews

def apply_reviews(df, reviews):
    valid_actions = {"", "keep", "correct", "exclude"}
    unknown_actions = set(reviews["action"]) - valid_actions

    if unknown_actions:
        raise ValueError("Unknown actions in price_reviews.csv")

    if (
        reviews["action"].eq("correct") &
        reviews["corrected_price"].isna()
    ).any():
        raise ValueError("Every correct action needs a corrected price")

    review_by_url = reviews.set_index("url")
    actions = df["url"].map(review_by_url["action"]).fillna("")
    corrected_prices = pd.to_numeric(df["url"].map(review_by_url["corrected_price"]), errors="coerce")

    correct = actions.eq("correct")
    exclude = actions.eq("exclude")

    df = df.copy()
    df.loc[correct, "price"] = corrected_prices.loc[correct]
    df = df.loc[~exclude].copy()

    print(f"Corrections applied: {int(correct.sum())}")
    print(f"Listings excluded: {int(exclude.sum())}")
    print(f"Rows remaining: {len(df)}")

    return df

def make_features(df):
    X = df[FEATURE].copy()

    for column in CATEGORICAL_FEATURES:
        X[column] = X[column].fillna("unknown").astype(str)

    y = df["price"].copy()
    return X, y

def make_model(verbose):
    return CatBoostRegressor(**MODEL_SETTINGS, verbose = verbose)

def find_suspects(df, model, review_source):
    X, y = make_features(df)
    predictions = pd.Series(model.predict(X), index = df.index)

    results = df.copy()
    results["predicted_price"] = predictions
    results["absolute_error"] = (y - predictions).abs()
    results["percentage_error"] = (results["absolute_error"] / y.where(y > 0)) * 100
    results["review_source"] = review_source

    mask = (
        (results["percentage_error"] > SUSPICIOUS_PERCENT_ERROR) |
        (results["absolute_error"] > SUSPICIOUS_ABSOLUTE_ERROR)
    )

    suspects = results.loc[mask].copy()
    suspects = suspects.sort_values("percentage_error", ascending=False)
    suspects = suspects.loc[:, CANDIDATE_COLUMNS]
    suspects = suspects.drop_duplicates(subset="url")

    return suspects

def add_new_candidates(reviews, candidates):
    if candidates is None:
        raise ValueError("find_suspects() returned none; check that it returns suspects")

    if candidates.empty:
        return reviews, 0
    
    existing_urls = set(reviews["url"].dropna().astype(str))
    new_rows = candidates.loc[~candidates["url"].astype(str).isin(existing_urls)].copy()

    if new_rows.empty:
        return reviews, 0

    for column in REVIEW_COLUMNS:
        new_rows[column] = ""

    reviews = pd.concat([reviews, new_rows[ALL_REVIEW_COLUMNS]], ignore_index=True)

    csv_reviews = reviews.copy()
    for column in ["predicted_price", "absolute_error", "percentage_error"]:
        values = pd.to_numeric(csv_reviews[column], errors="coerce")
        csv_reviews[column] = values.map(lambda value: f"{value:.2f}" if pd.notna(value) else "")

    csv_reviews = csv_reviews.sort_values("percentage_error", ascending=True)
    csv_reviews.to_csv(REVIEWS_FILE, index=False)
    return reviews, len(new_rows)

def main():
    df = load_cars()
    reviews = load_reviews()
    df = apply_reviews(df, reviews)

    train_df = df.loc[df["listing_date"] < TEST_CUTOFF].copy()
    test_df = df.loc[df["listing_date"] >= TEST_CUTOFF].copy()

    audit_train_df = train_df.loc[train_df["listing_date"] < AUDIT_CUTOFF].copy()
    audit_test_df = train_df.loc[train_df["listing_date"] >= AUDIT_CUTOFF].copy()

    print("Audit model training rows:", len(audit_train_df))
    print("Training-period rows to review:", len(audit_test_df))

    audit_X, audit_y = make_features(audit_train_df)
    audit_model = make_model(verbose=False)
    audit_model.fit(audit_X, audit_y, cat_features=CATEGORICAL_FEATURES)

    candidates = find_suspects(audit_test_df, audit_model, "training_audit")
    reviews, added = add_new_candidates(reviews, candidates)
    print("New training-period review candidates:", added)

    X_train, y_train = make_features(train_df)
    X_test, y_test = make_features(test_df)

    model = make_model(verbose=100)
    model.fit(X_train, y_train, cat_features=CATEGORICAL_FEATURES)

    predictions = pd.Series(model.predict(X_test), index = y_test.index)
    absolute_errors = (y_test - predictions).abs()
    percentage_errors = (absolute_errors / y_test.where(y_test > 0)) * 100

    baseline_price = y_train.median()
    baseline_errors = (y_test - baseline_price).abs()

    print(f"Test MAE: €{absolute_errors.mean():,.0f}")
    print(f"Baseline MAE: €{baseline_errors.mean():,.0f}")
    print("Absolute error summary:")
    print(absolute_errors.describe())
    print("Percentage error summary:")
    print(percentage_errors.describe())


if __name__ == "__main__":
    main()   
