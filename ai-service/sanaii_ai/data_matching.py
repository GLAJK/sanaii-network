"""Synthetic craftsmen, customer jobs and company requests for training the rankers.

Ground truth: relevance labels come from a *hidden* utility function (non-linear, with urgency
interactions + noise) that is different from the hand-written baseline formula. In production the
label would be real outcomes (quote accepted / craftsman hired / job completed well).
"""
import math
import numpy as np
import pandas as pd
from .config import CITIES, ALL_SUBS, SUB_TO_CAT, ALL_CATS, SEED


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def _point_near(city, rng, radius_km=12):
    lat, lon, _ = CITIES[city]
    d, th = rng.uniform(0, radius_km), rng.uniform(0, 2 * math.pi)
    return lat + (d / 111) * math.sin(th), lon + (d / (111 * math.cos(math.radians(lat)))) * math.cos(th)


def generate_craftsmen(n=800, seed=SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cities = list(CITIES)
    rows = []
    for i in range(n):
        sub = rng.choice(ALL_SUBS)
        city = rng.choice(cities, p=np.array([.2, .15, .1, .15, .1, .08, .07, .08, .07]))
        lat, lon = _point_near(city, rng)
        n_rev = int(rng.gamma(2, 12))
        rows.append({
            "craftsman_id": i, "category": SUB_TO_CAT[sub], "subcategory": sub, "city": city, "lat": lat, "lon": lon,
            "rating": float(np.clip(rng.normal(4.2, 0.5), 2.0, 5.0)), "n_reviews": n_rev,
            "experience_years": int(np.clip(rng.gamma(3, 3), 0, 40)),
            "response_min": float(np.clip(rng.lognormal(3.2, 0.8), 2, 600)),
            "available_now": int(rng.random() < 0.45),
            "next_available_days": int(rng.integers(0, 15)),
            "price_level": float(np.clip(rng.normal(1.0, 0.25), 0.5, 1.8)),
            "verified": int(rng.random() < 0.7),
            "completion_rate": float(np.clip(rng.normal(0.9, 0.08), 0.5, 1.0)),
            "factory_jobs": int(rng.poisson(4 if SUB_TO_CAT[sub] == "factory" else 0.5)),
        })
    return pd.DataFrame(rows)


def bayes_rating(rating, n, prior=4.0, k=10):
    return (rating * n + prior * k) / (n + k)


# ------------------------------------------------------------------ customer job -> craftsman
JOB_FEATURES = ["category_match", "subcategory_match", "distance_km", "rating", "n_reviews", "bayes_rating",
                "experience_years", "response_min", "available_now", "price_level", "price_gap",
                "verified", "completion_rate", "urgency"]


def job_pair_features(job: dict, c: pd.DataFrame) -> pd.DataFrame:
    """Feature matrix for one job vs. a DataFrame of candidate craftsmen."""
    f = pd.DataFrame(index=c.index)
    f["category_match"] = (c["category"] == job["category"]).astype(int)
    f["subcategory_match"] = (c["subcategory"] == job.get("subcategory")).astype(int)
    f["distance_km"] = haversine_km(job["lat"], job["lon"], c["lat"], c["lon"])
    f["rating"] = c["rating"]
    f["n_reviews"] = c["n_reviews"]
    f["bayes_rating"] = bayes_rating(c["rating"], c["n_reviews"])
    f["experience_years"] = c["experience_years"]
    f["response_min"] = c["response_min"]
    f["available_now"] = c["available_now"]
    f["price_level"] = c["price_level"]
    f["price_gap"] = (c["price_level"] - job.get("budget_level", 1.0)).abs()
    f["verified"] = c["verified"]
    f["completion_rate"] = c["completion_rate"]
    f["urgency"] = job.get("urgency", 1)
    return f[JOB_FEATURES]


def _job_utility(f: pd.DataFrame, rng) -> np.ndarray:
    urg = f["urgency"].values
    u = (0.6 * f["subcategory_match"].values
         - 1.3 * (1 - np.exp(-f["distance_km"].values / 15)) * (1 + 0.5 * (urg == 2))
         + 1.4 * (f["bayes_rating"].values - 4.0)
         - 0.55 * np.log1p(f["response_min"].values / 10) * (1 + urg * 0.5)
         + f["available_now"].values * np.where(urg == 2, 1.0, 0.3)
         - 0.7 * f["price_gap"].values
         + 0.45 * f["verified"].values
         + 2.0 * (f["completion_rate"].values - 0.85)
         + 0.02 * np.minimum(f["experience_years"].values, 15))
    return u + rng.normal(0, 0.3, len(u))


def _grade(u: np.ndarray, match: np.ndarray) -> np.ndarray:
    """Graded relevance within one job: wrong trade=0; best 20% =3; next 30% =2; rest=1."""
    rel = np.zeros(len(u), dtype=int)
    idx = np.where(match == 1)[0]
    if len(idx) == 0:
        return rel
    order = idx[np.argsort(-u[idx])]
    n = len(order)
    for rank, j in enumerate(order):
        rel[j] = 3 if rank < max(1, round(.2 * n)) else 2 if rank < round(.5 * n) else 1
    return rel


def generate_job_ranking(craftsmen: pd.DataFrame, n_jobs=1500, n_cand=15, seed=SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 1)
    cities = list(CITIES)
    out = []
    for jid in range(n_jobs):
        sub = rng.choice(ALL_SUBS)
        city = rng.choice(cities)
        lat, lon = _point_near(city, rng)
        job = {"category": SUB_TO_CAT[sub], "subcategory": sub, "lat": lat, "lon": lon,
               "urgency": int(rng.choice([0, 1, 2], p=[.25, .5, .25])), "budget_level": float(np.clip(rng.normal(1, .2), .6, 1.6))}
        same = craftsmen[craftsmen.category == job["category"]]
        other = craftsmen[craftsmen.category != job["category"]]
        cand = pd.concat([same.sample(min(len(same), n_cand - 4), random_state=int(rng.integers(1e9))),
                          other.sample(4, random_state=int(rng.integers(1e9)))])
        f = job_pair_features(job, cand)
        f["job_id"] = jid
        f["craftsman_id"] = cand["craftsman_id"].values
        u = _job_utility(f, rng)
        f["relevance"] = _grade(u, f["category_match"].values)
        out.append(f)
    return pd.concat(out, ignore_index=True)


# ------------------------------------------------------------------ company -> craftsmen
COMPANY_FEATURES = ["category_match", "subcategory_match", "distance_km", "rating", "n_reviews", "experience_years",
                    "exp_gap", "available_by_start", "next_available_days", "verified", "completion_rate",
                    "factory_jobs", "workers_needed", "start_in_days"]


def company_pair_features(req: dict, c: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=c.index)
    f["category_match"] = (c["category"] == req["category"]).astype(int)
    f["subcategory_match"] = (c["subcategory"] == req.get("subcategory")).astype(int)
    f["distance_km"] = haversine_km(req["lat"], req["lon"], c["lat"], c["lon"])
    f["rating"] = c["rating"]
    f["n_reviews"] = c["n_reviews"]
    f["experience_years"] = c["experience_years"]
    f["exp_gap"] = c["experience_years"] - req.get("min_experience", 0)
    f["available_by_start"] = (c["next_available_days"] <= req.get("start_in_days", 7)).astype(int)
    f["next_available_days"] = c["next_available_days"]
    f["verified"] = c["verified"]
    f["completion_rate"] = c["completion_rate"]
    f["factory_jobs"] = c["factory_jobs"]
    f["workers_needed"] = req.get("workers_needed", 1)
    f["start_in_days"] = req.get("start_in_days", 7)
    return f[COMPANY_FEATURES]


def _company_utility(f: pd.DataFrame, rng) -> np.ndarray:
    u = (0.5 * f["subcategory_match"].values
         - 0.9 * (1 - np.exp(-f["distance_km"].values / 40))
         + 1.0 * (bayes_rating(f["rating"].values, f["n_reviews"].values) - 4.0)
         + 0.12 * np.clip(f["exp_gap"].values, -6, 6)
         + 1.1 * f["available_by_start"].values
         + 0.8 * f["verified"].values
         + 1.8 * (f["completion_rate"].values - 0.85)
         + 0.18 * np.minimum(f["factory_jobs"].values, 6))
    return u + rng.normal(0, 0.3, len(u))


def generate_company_ranking(craftsmen: pd.DataFrame, n_req=800, n_cand=20, seed=SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 2)
    cities = list(CITIES)
    out = []
    for rid in range(n_req):
        sub = rng.choice(ALL_SUBS)
        city = rng.choice(cities)
        lat, lon = _point_near(city, rng, 8)
        req = {"category": SUB_TO_CAT[sub], "subcategory": sub, "lat": lat, "lon": lon,
               "workers_needed": int(rng.integers(1, 9)), "start_in_days": int(rng.integers(0, 21)),
               "min_experience": int(rng.integers(0, 11))}
        pool = craftsmen[craftsmen.verified == 1]                       # companies only see verified craftsmen
        same, other = pool[pool.category == req["category"]], pool[pool.category != req["category"]]
        cand = pd.concat([same.sample(min(len(same), n_cand - 5), random_state=int(rng.integers(1e9))),
                          other.sample(5, random_state=int(rng.integers(1e9)))])
        f = company_pair_features(req, cand)
        f["request_id"] = rid
        f["craftsman_id"] = cand["craftsman_id"].values
        f["relevance"] = _grade(_company_utility(f, rng), f["category_match"].values)
        out.append(f)
    return pd.concat(out, ignore_index=True)
