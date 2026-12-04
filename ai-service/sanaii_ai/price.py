"""Module 4 - fair price-range estimation from similar completed jobs.

Three gradient-boosting models on log(price): median (squared error) + 10th / 90th percentile
(quantile loss) -> a price *range*, which is more useful for negotiation than a single number.
Synthetic prices (EGP) are illustrative only; replace `generate_price_data` with real completed jobs.
"""
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from .config import ALL_SUBS, CITIES, MODEL_DIR, SEED, SUB_TO_CAT, ALL_CATS

MODEL_PATH = MODEL_DIR / "price_model.joblib"
BASE_PRICE = {"engine": 600, "brakes": 350, "car_electric": 300, "car_ac": 400, "wiring": 800, "lighting": 400,
              "panel": 500, "leaks": 250, "drainage": 250, "heater": 350, "furniture": 2500, "doors": 1200,
              "gates": 3500, "railings": 3000, "interior": 3000, "exterior": 5000, "welding": 2500,
              "machine_maint": 2000, "lathe": 1500}
SIZE_MULT = {0: 0.6, 1: 1.0, 2: 1.8}
URGENCY_MULT = {0: 0.95, 1: 1.0, 2: 1.3}
FEATURES = ["subcategory", "city", "urgency", "size_level", "materials_included", "craftsman_rating", "craftsman_experience"]


def generate_price_data(n=6000, seed=SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cities = list(CITIES)
    rows = []
    for _ in range(n):
        sub = rng.choice(ALL_SUBS)
        city = rng.choice(cities)
        urg, size = int(rng.choice([0, 1, 2], p=[.25, .55, .2])), int(rng.choice([0, 1, 2], p=[.3, .5, .2]))
        mat = int(rng.random() < 0.4)
        rating, exp = float(np.clip(rng.normal(4.2, .5), 2, 5)), int(np.clip(rng.gamma(3, 3), 0, 40))
        price = (BASE_PRICE[sub] * CITIES[city][2] * SIZE_MULT[size] * URGENCY_MULT[urg] * (1.5 if mat else 1.0)
                 * (1 + 0.012 * min(exp, 20)) * (1 + 0.05 * (rating - 4)) * rng.lognormal(0, 0.18))
        rows.append(dict(subcategory=sub, city=city, urgency=urg, size_level=size, materials_included=mat,
                         craftsman_rating=rating, craftsman_experience=exp, price=round(price, -1)))
    return pd.DataFrame(rows)


class PriceEstimator:
    def __init__(self):
        self.sub_idx = {s: i for i, s in enumerate(ALL_SUBS)}
        self.city_idx = {c: i for i, c in enumerate(CITIES)}
        self.models = {}

    def _X(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[FEATURES].copy()
        X["subcategory"] = X["subcategory"].map(self.sub_idx)
        X["city"] = X["city"].map(self.city_idx).fillna(0)
        return X

    def fit(self, df):
        X, y = self._X(df), np.log(df["price"])
        kw = dict(n_estimators=250, max_depth=3, learning_rate=0.08, random_state=SEED)
        self.models["median"] = GradientBoostingRegressor(loss="squared_error", **kw).fit(X, y)
        self.models["low"] = GradientBoostingRegressor(loss="quantile", alpha=0.10, **kw).fit(X, y)
        self.models["high"] = GradientBoostingRegressor(loss="quantile", alpha=0.90, **kw).fit(X, y)
        self.baseline_ = df.groupby("subcategory")["price"].median().to_dict()
        return self

    def predict(self, df) -> pd.DataFrame:
        X = self._X(df)
        out = pd.DataFrame({k: np.exp(m.predict(X)) for k, m in self.models.items()}, index=df.index)
        out["low"], out["high"] = np.minimum(out["low"], out["median"]), np.maximum(out["high"], out["median"])
        return out

    def evaluate(self, df) -> dict:
        p = self.predict(df)
        base = df["subcategory"].map(self.baseline_)
        y = df["price"]
        return {
            "model_MAE_EGP": round(mean_absolute_error(y, p["median"]), 1),
            "model_RMSE_EGP": round(mean_squared_error(y, p["median"]) ** 0.5, 1),
            "model_MAPE_%": round(float(np.mean(np.abs(y - p["median"]) / y)) * 100, 1),
            "baseline_MAE_EGP(per-subcategory median)": round(mean_absolute_error(y, base), 1),
            "baseline_MAPE_%": round(float(np.mean(np.abs(y - base) / y)) * 100, 1),
            "interval_coverage_%(target 80)": round(float(np.mean((y >= p["low"]) & (y <= p["high"]))) * 100, 1),
            "mean_interval_width_EGP": round(float(np.mean(p["high"] - p["low"])), 1),
        }

    def estimate(self, subcategory, city=None, urgency=1, size_level=1, materials_included=0,
                 craftsman_rating=4.2, craftsman_experience=5) -> dict:
        city = city if city in CITIES else "القاهرة"
        row = pd.DataFrame([dict(subcategory=subcategory, city=city, urgency=urgency, size_level=size_level,
                                 materials_included=materials_included, craftsman_rating=craftsman_rating,
                                 craftsman_experience=craftsman_experience)])
        p = self.predict(row).iloc[0]
        r = lambda v: int(round(v / 10.0) * 10)
        return {"currency": "EGP", "low": r(p["low"]), "median": r(p["median"]), "high": r(p["high"]),
                "note_ar": "السعر تقديري بناءً على شغل مشابه ومش ملزم لأي طرف."}

    def save(self, path=MODEL_PATH):
        joblib.dump(self, path)

    @staticmethod
    def load(path=MODEL_PATH):
        return joblib.load(path)
