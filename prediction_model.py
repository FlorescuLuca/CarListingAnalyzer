import json
from typing import Union

import pandas as pd
from catboost import CatBoostRegressor

from config import DATA_DIR, CARS_FILE, MODEL_FILE
from models import Car


FEATURES = [
    "make",
    "model",
    "year",
    "mileage",
    "fuel",
    "transmission",
    "engine_capacity",
    "power",
]
CATEGORICAL_FEATURES = ["make", "model", "fuel", "transmission"]
NUMERICAL_FEATURES = ["year", "mileage", "engine_capacity", "power"]

TRAIN_FRACTION = 0.80

MODEL_SETTINGS = {
    "iterations": 1995,
    "learning_rate": 0.07,
    "depth": 12,
    "loss_function": "MAE",
    "random_seed": 42,
    "allow_writing_files": False,
}


def load_cars() -> pd.DataFrame:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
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

    invalid_prices = df["price"] <= 0
    if invalid_prices.any():
        print(f"Excluding {int(invalid_prices.sum())} rows with non-positive prices")
        df = df.loc[~invalid_prices].copy()

    return df


def split_data(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.sort_values("listing_date").reset_index(drop=True)

    train_end = int(len(df) * TRAIN_FRACTION)

    train_df = df.iloc[:train_end].copy()
    test_df = df.iloc[train_end:].copy()

    return train_df, test_df


def make_features(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    X = df[FEATURES].copy()

    for column in CATEGORICAL_FEATURES:
        X[column] = X[column].fillna("unknown").astype(str)

    y = df["price"].copy()
    return X, y


def test_model() -> None:
    df = load_cars()

    train_df, test_df = split_data(df)

    X_train, y_train = make_features(train_df)
    X_test, y_test = make_features(test_df)

    model = CatBoostRegressor(**MODEL_SETTINGS, verbose=100)
    model.fit(X_train, y_train, cat_features=CATEGORICAL_FEATURES)

    predictions = pd.Series(model.predict(X_test), index=y_test.index)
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


def save_model() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    df = load_cars()

    X, y = make_features(df)

    model = CatBoostRegressor(**MODEL_SETTINGS, verbose=100)
    model.fit(X, y, cat_features=CATEGORICAL_FEATURES)

    model.save_model(str(MODEL_FILE))
    print("Saved model")


def load_model() -> CatBoostRegressor:
    model = CatBoostRegressor()
    model.load_model(str(MODEL_FILE))
    return model


def predict_listing(car: Car, model: CatBoostRegressor) -> float:
    values = {feature: getattr(car, feature) for feature in FEATURES}
    X = pd.DataFrame([values], columns=FEATURES)

    for column in NUMERICAL_FEATURES:
        X[column] = pd.to_numeric(X[column], errors="coerce")
    for column in CATEGORICAL_FEATURES:
        X[column] = X[column].fillna("unknown").astype(str)

    return float(model.predict(X)[0])
