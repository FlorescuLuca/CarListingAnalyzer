import json
from pathlib import Path

import copy
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader

PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
CARS_FILE = DATA_DIR / "cars.json"

NUMERICAL_FEATURES = ["year", "mileage", "engine_capacity", "power"]
CATEGORICAL_FEATURES = ["make", "model", "fuel", "transmission"]

VALIDATION_CUTOFF = pd.Timestamp("2026-10-27")
TEST_CUTOFF = pd.Timestamp("2026-11-1")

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

    invalid_price = df["price"].isna() | (df["price"] <= 0)
    if invalid_price.any():
        print(f"Excluding {int(invalid_price.sum())} rows with invalid price")
        df = df.loc[~invalid_price].copy()

    return df

def fit_preprocessor(train_df):
    prep = {
        "numeric": {},
        "categories": {},
    }

    for feature in NUMERICAL_FEATURES:
        values = pd.to_numeric(train_df[feature], errors="coerce")
        median = values.median()
        filled = values.fillna(median)

        mean = filled.mean()
        std = filled.std()

        if pd.isna(std) or std == 0:
            std = 1.0

        prep["numeric"][feature] = {
            "median": float(median),
            "mean": float(mean),
            "std": float(std),
        }

    for feature in CATEGORICAL_FEATURES:
        values = train_df[feature].fillna("unknown").astype(str)
        categories = sorted(values.unique())

        prep["categories"][feature] = {
            category: index + 1 for index, category in enumerate(categories)
        }

    return prep

def transform_features(df, prep):
    numeric_features = []

    for feature in NUMERICAL_FEATURES:
        settings = prep["numeric"][feature]

        values = pd.to_numeric(df[feature], errors="coerce")
        values = values.fillna(settings["median"])

        scaled = (values - settings["mean"]) / settings["std"]
        numeric_features.append(scaled.to_numpy(dtype=np.float32))

    numeric_array = np.column_stack(numeric_features)

    categorical_features = []

    for feature in CATEGORICAL_FEATURES:
        category_map = prep["categories"][feature]
        values = df[feature].fillna("unknown").astype(str)

        ids = [category_map.get(value, 0) for value in values]
        categorical_features.append(np.asarray(ids, dtype=np.int64))

    categorical_array = np.column_stack(categorical_features)

    return numeric_array, categorical_array

class CarPriceDataset(Dataset):
    def __init__(self, numeric_array, categorical_array, prices):
        self.numeric = torch.tensor(numeric_array, dtype=torch.float32)
        self.categorical = torch.tensor(categorical_array, dtype=torch.int64)
        self.targets = torch.tensor(np.log(prices.to_numpy(dtype=np.float32)), dtype=torch.float32)

    def __len__(self):
        return len(self.targets)

    def __getitem__(self, index):
        return (
            self.numeric[index],
            self.categorical[index],
            self.targets[index],
        )

class CarPriceModel(nn.Module):
    def __init__(self, prep):
        super().__init__()

        self.embeddings = nn.ModuleList()
        embedding_width = 0

        for feature in CATEGORICAL_FEATURES:
            vocab_size = len(prep["categories"][feature]) + 1
            embedding_dim = min(50, max(2, vocab_size // 2))

            self.embeddings.append(nn.Embedding(vocab_size, embedding_dim))
            embedding_width += embedding_dim

        input_width = len(NUMERICAL_FEATURES) + embedding_width

        self.layers = nn.Sequential(
            nn.Linear(input_width, 128),
            nn.ReLU(),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )

    def forward(self, numeric, categorical):
        embedded_columns = []

        for index, embedding in enumerate(self.embeddings):
            category_ids = categorical[:, index]
            embedded_columns.append(embedding(category_ids))

        all_features = torch.cat([numeric, *embedded_columns], dim=1)

        log_price_prediction = self.layers(all_features).squeeze(1)
        return log_price_prediction

def train_one_epoch(model, train_loader, optimizer, loss_fn):
    model.train()
    total_loss = 0.0

    for numeric, categorical, target in train_loader:
        optimizer.zero_grad()

        prediction = model(numeric, categorical)
        loss = loss_fn(prediction, target)

        loss.backward()
        optimizer.step()

        total_loss += loss.item() * len(target)

    return total_loss / len(train_loader.dataset)

def evaluate_mae_euros(model, validation_loader):
    model.eval()
    total_absolute_error = 0.0

    with torch.no_grad():
        for numeric, categorical, log_price in validation_loader:
            predicted_log_price = model(numeric, categorical)

            predicted_price = torch.exp(predicted_log_price)
            actual_price = torch.exp(log_price)

            total_absolute_error += (predicted_price - actual_price).abs().sum().item()

    return total_absolute_error / len(validation_loader.dataset)

def predict_prices(model, data_loader):
    model.eval()
    predictions = []

    with torch.no_grad():
        for numeric, categorical, _ in data_loader:
            log_price = model(numeric, categorical)
            price = torch.exp(log_price)
            predictions.extend(price.cpu().numpy())

    return np.asarray(predictions)

def report_results(
    model,
    train_df,
    validation_df,
    test_df,
    validation_loader,
    test_loader,
    best_validation_mae,
    best_epoch,
):
    training_median = train_df["price"].median()

    validation_baseline_mae = (
        validation_df["price"] - training_median
    ).abs().mean()

    test_mae = evaluate_mae_euros(model, test_loader)
    test_baseline_mae = (
        test_df["price"] - training_median
    ).abs().mean()

    predicted_prices = predict_prices(model, test_loader)

    test_results = pd.DataFrame({
        "actual_price": test_df["price"].to_numpy(),
        "predicted_price": predicted_prices,
    })

    test_results["absolute_error"] = (
        test_results["actual_price"] - test_results["predicted_price"]
    ).abs()

    test_results["absolute_percentage_error"] = (
        test_results["absolute_error"] / test_results["actual_price"] * 100
    )

    test_results["price_band"] = pd.cut(
        test_results["actual_price"],
        bins=[0, 10_000, 20_000, 40_000, 80_000, np.inf],
        labels=["Under €10k", "€10k–€20k", "€20k–€40k", "€40k–€80k", "Over €80k"],
        include_lowest=True,
    )

    band_report = test_results.groupby("price_band", observed=True).agg(
        listings=("absolute_error", "size"),
        mae=("absolute_error", "mean"),
        median_absolute_percentage_error=("absolute_percentage_error", "median"),
    )

    print(f"Median baseline validation MAE: €{validation_baseline_mae:,.0f}")
    print(f"Best validation MAE: €{best_validation_mae:,.0f} at epoch {best_epoch}")
    print(band_report)
    print(f"Test MAE: €{test_mae:,.0f}")
    print(f"Median baseline test MAE: €{test_baseline_mae:,.0f}")

def load_trained_model():
    artifact = torch.load(
        DATA_DIR / "car_price_model.pt",
        map_location="cpu",
        weights_only=True,
    )

    prep = artifact["prep"]
    model = CarPriceModel(prep)
    model.load_state_dict(artifact["model_state"])
    model.eval()

    return model, prep

def predict_listing(listing, model, prep):
    listing_df = pd.DataFrame([listing])
    numeric, categorical = transform_features(listing_df, prep)

    numeric_tensor = torch.tensor(numeric, dtype=torch.float32)
    categorical_tensor = torch.tensor(categorical, dtype=torch.int64)

    with torch.no_grad():
        predicted_log_price = model(numeric_tensor, categorical_tensor)
        predicted_price = torch.exp(predicted_log_price)

    return predicted_price.item()

def train_model():
    df = load_cars()

    train_df = df.loc[df["listing_date"] < VALIDATION_CUTOFF].copy()
    validation_df = df.loc[(df["listing_date"] >= VALIDATION_CUTOFF) & (df["listing_date"] < TEST_CUTOFF)].copy()
    test_df = df.loc[df["listing_date"] >= TEST_CUTOFF].copy()

    prep = fit_preprocessor(train_df)

    train_num, train_cat = transform_features(train_df, prep)
    train_dataset = CarPriceDataset(
        train_num,
        train_cat,
        train_df["price"],
    )
    train_loader = DataLoader(
        train_dataset,
        batch_size = 256,
        shuffle = True,
    )

    validation_num, validation_cat = transform_features(validation_df, prep)
    validation_dataset = CarPriceDataset(
        validation_num,
        validation_cat,
        validation_df["price"],
    )
    validation_loader = DataLoader(
        validation_dataset,
        batch_size = 256,
        shuffle = False,
    )

    test_num, test_cat = transform_features(test_df, prep)
    test_dataset = CarPriceDataset(
        test_num,
        test_cat,
        test_df["price"],
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size = 256,
        shuffle = False,
    )

    torch.manual_seed(2026)
    model = CarPriceModel(prep)

    loss_fn = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=0.001)

    best_validation_mae = float("inf")
    best_epoch = 0
    best_state = None

    for epoch in range(20):
        train_loss = train_one_epoch(model, train_loader, optimizer, loss_fn)
        validation_mae = evaluate_mae_euros(model, validation_loader)

        if validation_mae < best_validation_mae:
            best_validation_mae = validation_mae
            best_epoch = epoch + 1
            best_state = copy.deepcopy(model.state_dict())

        print(
            f"Epoch {epoch + 1:02d} | "
            f"train log-MSE: {train_loss:.4f} | "
            f"validation MAE: €{validation_mae:,.0f}"
        )

    model.load_state_dict(best_state)

    artifact = {
        "model_state": model.state_dict(),
        "prep": prep,
        "numerical_features": NUMERICAL_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
    }

    torch.save(artifact, DATA_DIR / "car_price_model.pt")

    report_results(
        model,
        train_df,
        validation_df,
        test_df,
        validation_loader,
        test_loader,
        best_validation_mae,
        best_epoch,
    )

def predict_example():
    example_car = {
            "make": "mercedes benz",
            "model": "cla 200",
            "year": 2025,
            "mileage": 22844,
            "fuel": "benzina",
            "transmission": "automata",
            "engine_capacity": 1332,
            "power": 163,
        }
    
    model, prep = load_trained_model()
    price = predict_listing(example_car, model, prep)
    print(f"Estimated typical asking price: €{price:,.0f}")

def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["train", "predict"])
    args = parser.parse_args()

    if args.command == "train":
        train_model()
    else:
        predict_example()

if __name__ == "__main__":
    main()