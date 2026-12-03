"""Modules 2 & 7 - ranking craftsmen for a customer job, and for a company request.

Model  : HistGradientBoostingRegressor on pair features (pointwise learning-to-rank).
Baseline: hand-weighted linear score (what you would write without ML).
Metrics: NDCG@k, Precision@k, Hit@1 (computed per job, then averaged).
"""
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import ndcg_score

from .config import MODEL_DIR, CITIES, SEED
from .data_matching import (JOB_FEATURES, COMPANY_FEATURES, job_pair_features, company_pair_features)

JOB_MODEL_PATH = MODEL_DIR / "job_ranker.joblib"
COMPANY_MODEL_PATH = MODEL_DIR / "company_ranker.joblib"


# ------------------------------------------------------------------ baselines
def job_baseline_score(f: pd.DataFrame) -> np.ndarray:
    s = (0.30 * f["category_match"] + 0.25 * (f["rating"] - 1) / 4
         + 0.25 * (1 - np.minimum(f["distance_km"], 50) / 50)
         + 0.10 * f["available_now"] + 0.10 * (1 - np.minimum(f["response_min"], 120) / 120))
    return (s * f["category_match"].replace(0, 0.01)).values      # wrong trade always last


def company_baseline_score(f: pd.DataFrame) -> np.ndarray:
    s = (0.3 * (f["rating"] - 1) / 4 + 0.3 * (1 - np.minimum(f["distance_km"], 100) / 100)
         + 0.2 * np.clip(f["experience_years"], 0, 15) / 15 + 0.2 * f["available_by_start"])
    return (s * f["category_match"].replace(0, 0.01)).values


# ------------------------------------------------------------------ model wrapper
class Ranker:
    def __init__(self, features, baseline_fn, group_col):
        self.features, self.baseline_fn, self.group_col = features, baseline_fn, group_col
        self.model = HistGradientBoostingRegressor(max_iter=250, learning_rate=0.07, max_depth=5, random_state=SEED)

    def fit(self, df):
        self.model.fit(df[self.features], df["relevance"])
        return self

    def score(self, f: pd.DataFrame) -> np.ndarray:
        s = self.model.predict(f[self.features])
        return np.where(f["category_match"].values == 1, s, s - 10)    # hard filter: wrong trade last

    # --------------- evaluation
    def evaluate(self, df, k=5, same_trade_only=True) -> dict:
        """same_trade_only=True ranks only candidates of the right trade (the hard, honest test);
        wrong-trade candidates are trivially filtered out and would inflate the scores."""
        res = {"model": [], "baseline": [], "random": []}
        rng = np.random.default_rng(SEED)
        stats = {n: {"ndcg": [], "p3": [], "hit1": []} for n in res}
        for _, g in df.groupby(self.group_col):
            if same_trade_only:
                g = g[g["category_match"] == 1]
            if len(g) < 3 or g["relevance"].max() == 0:
                continue
            y = g["relevance"].values
            for name, s in (("model", self.score(g)), ("baseline", self.baseline_fn(g)), ("random", rng.random(len(g)))):
                stats[name]["ndcg"].append(ndcg_score([y], [s], k=k))
                top3 = np.argsort(-s)[:3]
                stats[name]["p3"].append(float(np.mean(y[top3] >= 2)))
                stats[name]["hit1"].append(float(y[np.argmax(s)] == 3))
        return {n: {f"NDCG@{k}": round(float(np.mean(v["ndcg"])), 4), "Precision@3(rel>=2)": round(float(np.mean(v["p3"])), 4),
                    "Hit@1(best)": round(float(np.mean(v["hit1"])), 4)} for n, v in stats.items()}

    def feature_importance(self, df, n=400):
        from sklearn.inspection import permutation_importance
        s = df.sample(min(n * 10, len(df)), random_state=SEED)
        r = permutation_importance(self.model, s[self.features], s["relevance"], n_repeats=3, random_state=SEED)
        return dict(sorted(zip(self.features, np.round(r.importances_mean, 4)), key=lambda x: -x[1]))

    def save(self, path):
        joblib.dump(self, path)

    @staticmethod
    def load(path):
        return joblib.load(path)


def new_job_ranker():
    return Ranker(JOB_FEATURES, job_baseline_score, "job_id")


def new_company_ranker():
    return Ranker(COMPANY_FEATURES, company_baseline_score, "request_id")


# ------------------------------------------------------------------ API helpers
def _prep_candidates(candidates: list) -> pd.DataFrame:
    c = pd.DataFrame(candidates)
    defaults = {"n_reviews": 0, "rating": 4.0, "experience_years": 0, "response_min": 60, "available_now": 0,
                "next_available_days": 7, "price_level": 1.0, "verified": 0, "completion_rate": 0.9, "factory_jobs": 0}
    for col, val in defaults.items():
        if col not in c:
            c[col] = val
    if "lat" not in c or c["lat"].isna().any():
        for i, row in c.iterrows():
            if pd.isna(row.get("lat")) and row.get("city") in CITIES:
                c.loc[i, "lat"], c.loc[i, "lon"] = CITIES[row["city"]][:2]
    if "subcategory" not in c:
        c["subcategory"] = None
    return c


def _reasons(f: pd.DataFrame) -> list:
    """Human-readable reason codes for the top positives of each candidate (relative to the pool)."""
    out = []
    for i in f.index:
        r = []
        if f.loc[i, "subcategory_match"] == 1: r.append("تخصص مطابق تمامًا")
        if f["distance_km"].notna().all() and f.loc[i, "distance_km"] <= max(f["distance_km"].quantile(.25), 3): r.append("قريب منك")
        if "rating" in f and f.loc[i, "rating"] >= 4.5: r.append("تقييم مرتفع")
        if "response_min" in f and f.loc[i, "response_min"] <= f["response_min"].quantile(.25): r.append("رد سريع")
        if f.loc[i, "available_now"] == 1 if "available_now" in f else f.loc[i, "available_by_start"] == 1: r.append("متاح في الموعد")
        if f.loc[i, "verified"] == 1: r.append("حساب موثق")
        out.append(r[:4])
    return out


def rank_for_job(ranker: Ranker, job: dict, candidates: list, top_n: int = 10, max_distance_km: float = 60) -> list:
    """Candidates farther than `max_distance_km` from the job are dropped (set None to keep everyone)."""
    c = _prep_candidates(candidates)
    f = job_pair_features(job, c)
    if max_distance_km is not None:
        keep = f["distance_km"] <= max_distance_km
        c, f = c[keep], f[keep]
        if c.empty:
            return []
    c["score"] = ranker.score(f)
    c["distance_km"] = f["distance_km"].round(1)
    c["reasons_ar"] = _reasons(f.assign(rating=c["rating"], response_min=c["response_min"]))
    cols = [x for x in ("craftsman_id", "score", "distance_km", "reasons_ar") if x in c]
    c = c.sort_values("score", ascending=False).head(top_n)
    c["rank"] = range(1, len(c) + 1)
    return c[["rank"] + cols].replace({np.nan: None}).to_dict("records")


def rank_for_company(ranker: Ranker, req: dict, candidates: list, top_n: int = 20) -> dict:
    c = _prep_candidates(candidates)
    c = c[c["verified"] == 1] if "verified" in c else c               # companies see verified only
    if c.empty:
        return {"ranking": [], "team": [], "shortfall": req.get("workers_needed", 1)}
    f = company_pair_features(req, c)
    c["score"] = ranker.score(f)
    c["distance_km"] = f["distance_km"].round(1)
    c["reasons_ar"] = _reasons(f.assign(response_min=60, available_now=f["available_by_start"]))
    c = c.sort_values("score", ascending=False)
    ok = c[f.loc[c.index, "category_match"] == 1]
    need = int(req.get("workers_needed", 1))
    team = ok.head(need)
    cols = [x for x in ("craftsman_id", "score", "distance_km", "reasons_ar") if x in c]
    rank = c.head(top_n).copy()
    rank["rank"] = range(1, len(rank) + 1)
    return {"ranking": rank[["rank"] + cols].replace({np.nan: None}).to_dict("records"),
            "team": team[[x for x in ("craftsman_id", "score") if x in team]].to_dict("records"),
            "shortfall": max(0, need - len(team))}
