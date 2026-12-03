"""Module 5 - review analysis: genuine / fake / abusive detection + aspect-based summary.

Detection = TF-IDF text features + behavioural metadata (account age, reviews in last 24h, minutes
since job completion, near-duplicate similarity to other reviews of the same craftsman, rating/sentiment
mismatch, contact info / links) -> Logistic Regression.
Summary  = aspect lexicon (quality, price, punctuality, cleanliness, behaviour) over genuine reviews only.
"""
import random
import re
import joblib
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler

from .config import MODEL_DIR, SEED
from .text_utils import normalize_ar

MODEL_PATH = MODEL_DIR / "review_model.joblib"
LABELS = ["genuine", "fake", "abusive"]

# --------------------------------------------------------------------------- lexicons
INSULTS = ["حمار", "غبي", "كلب", "حيوان", "زباله", "قذر", "واطي", "ابن كلب", "حقير", "جاهل"]
ACCUSE = ["نصاب", "حرامي"]
ASPECTS = {   # aspect: (arabic name, keywords)
    "cleanliness": ("النظافة", ["نضف المكان", "نضافه", "وسخ", "سايب الزباله", "سايب المكان", "المكان نضيف"]),
    "punctuality": ("الالتزام بالمواعيد", ["ميعاد", "اتاخر", "في وقته", "جه بدري", "تاخير", "ساعتين", "جه في"]),
    "price": ("السعر", ["سعر", "تكلفه", "غالي", "رخيص", "مناسب", "اتفقنا", "حساب"]),
    "behavior": ("التعامل", ["احترام", "اتعامل", "ذوق", "محترم", "اسلوب", "بيرد", "شرحلي", "التليفون"]),
    "quality": ("جودة الشغل", ["شغل", "متقن", "صلح", "العطل", "رجع", "احترافي", "ممتاز", "وحش", "تمام"]),
}
NEG_CUES = ["اتاخر", "اعلي من", "رجع", "مش متقن", "مش بيرد", "مكانش بيرد", "وحش", "غالي", "وسخ", "تاخير", "سايب", "مش نضيف", "مش كويس", "ضعيف"]
POS_CUES = ["نضيف", "ممتاز", "في وقته", "بدري", "مناسب", "احترام", "ذوق", "متقن", "احترافي", "صلح", "تمام", "شرحلي", "بيرد", "محترم", "نضف المكان", "اول مره"]
_AR_NEG = [normalize_ar(x) for x in NEG_CUES]
_AR_POS = [normalize_ar(x) for x in POS_CUES]
_PHONE = re.compile(r"01[0125]\d{8}")
_URL = re.compile(r"(https?://|www\.|\.com|واتساب|واتس|whatsapp|t\.me)", re.I)

# --------------------------------------------------------------------------- synthetic data
GEN_POS = ["الاسطى شغله نضيف جدا", "جه في ميعاده بالظبط", "السعر كان مناسب", "خلص الشغل في ساعتين",
           "اتعامل باحترام وذوق", "نضف المكان بعد الشغل", "صلح العطل من اول مرة", "شرحلي المشكلة كانت ايه",
           "شغل متقن وانا مبسوط", "رد على التليفون من اول مرة", "ممتاز وهتعامل معاه تاني"]
GEN_NEG = ["اتاخر ساعتين عن الميعاد", "السعر كان اعلى من اللي اتفقنا عليه", "العطل رجع تاني بعد يومين",
           "الشغل مش متقن كفاية", "مكانش بيرد على التليفون", "سايب المكان وسخ بعد الشغل", "الشغل ضعيف ومش كويس"]
GEN_NEUTRAL = ["الشغل كان تمام بس اتاخر شوية", "السعر عادي والشغل مقبول", "الشغل كويس بس غالي شوية"]
FAKE_TEXTS = ["افضل صنايعي في مصر انصح بيه الكل", "ممتاز ممتاز ممتاز", "خدمة رائعة 100% جدا جدا",
              "شغل ولا اروع تعالوا عنده", "الاحسن في مصر كلها", "محترف وسريع ومميز جدا جدا جدا",
              "للتواصل واتساب 01{p}{q} خصم خاص", "ادخل على www.best-deals.com خصم", "اسوا صنايعي لا تتعاملوا معاه ابدا",
              "نصاب ومش شغال كويس خالص ابتعدوا عنه", "فيه صنايعي افضل منه كلموا 01{p}{q}"]
ABUSE_TEXTS = ["ده {i} و{a} ومش بيفهم حاجة", "يا {i} الشغل زباله", "{a} و{i} ابعدوا عنه", "الراجل ده {i} ومحدش يتعامل معاه",
               "اتاخر وكمان طلع {i} في الكلام", "{i} {i} مش هسيبه", "الشغل وحش ومعاه {a} واحد {i}"]


def _genuine_text(rng, rating):
    pool = GEN_POS if rating >= 4 else GEN_NEG if rating <= 2 else GEN_NEUTRAL + GEN_POS[:3] + GEN_NEG[:3]
    n = rng.choice([1, 2, 2, 3])
    t = rng.sample(pool, min(n, len(pool)))
    return " و".join(t) if rng.random() < .6 else ". ".join(t)


ABUSE_SOFT = ["قليل الادب وعديم الذوق", "الله يخرب بيته", "ما يتشرفش بيه حد", "هندمه على اللي عمله",
              "واحد معندوش دم ولا اخلاق", "ابعدوا عن البني ادم ده"]


def generate_reviews(n=6000, n_craftsmen=300, seed=SEED, label_noise=0.03) -> pd.DataFrame:
    """Overlapping, noisy synthetic reviews (so that metrics are not trivially 100%)."""
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        label = rng.choices(LABELS, weights=[.7, .18, .12])[0]
        cid = rng.randrange(n_craftsmen)
        if label == "genuine":
            rating = rng.choices([1, 2, 3, 4, 5], weights=[.05, .07, .13, .35, .4])[0]
            text = _genuine_text(rng, rating)
            if rng.random() < .10:                              # short genuine reviews
                text = rng.choice(["تمام", "شغل كويس", "ممتاز", "شكرا ليك", "حلو"])
            age = rng.randint(0, 20) if rng.random() < .22 else rng.randint(20, 1500)     # new real users exist
            last24 = rng.choices([0, 1, 2, 3, 4], [.75, .14, .06, .03, .02])[0]
            mins = rng.randint(0, 25) if rng.random() < .07 else rng.randint(25, 6000)
        elif label == "fake":
            rating = rng.choice([5, 5, 5, 1, 1])
            hard = rng.random() < 0.40                          # genuine-looking text from paid/fake accounts
            text = (_genuine_text(rng, 5) if hard and rating == 5 else _genuine_text(rng, 1) if hard else
                    rng.choice(FAKE_TEXTS).format(p=rng.choice("0125"), q=rng.randint(10000000, 99999999)))
            age = rng.randint(0, 25) if rng.random() < .6 else rng.randint(25, 500)       # some accounts are aged
            last24 = rng.choices([0, 1, 2, 3, 5, 8], [.15, .2, .2, .2, .15, .1])[0]
            mins = rng.randint(0, 10) if rng.random() < .35 else rng.randint(10, 30000)
        else:
            rating = rng.choice([1, 1, 2])
            if rng.random() < .3:
                text = rng.choice(ABUSE_SOFT)                       # abusive without lexicon words
            else:
                text = rng.choice(ABUSE_TEXTS).format(i=rng.choice(INSULTS), a=rng.choice(ACCUSE))
            if rng.random() < .35:
                text = _genuine_text(rng, 1) + ". " + text
            age, last24, mins = rng.randint(1, 800), rng.choices([0, 1, 2], [.7, .2, .1])[0], rng.randint(10, 3000)
        if rng.random() < label_noise:                          # annotator disagreement
            label = rng.choice([l for l in LABELS if l != label])
        rows.append(dict(text=text, rating=rating, craftsman_id=cid, account_age_days=age,
                         reviews_last_24h=last24, minutes_since_job=mins, label=label))
    df = pd.DataFrame(rows)
    df["dup_sim"] = near_duplicate_scores(df["text"].tolist(), df["craftsman_id"].tolist())
    return df


def near_duplicate_scores(texts, groups):
    """Max cosine similarity of each review to *another* review of the same craftsman."""
    norm = [normalize_ar(t) for t in texts]
    out = np.zeros(len(texts))
    by_group = {}
    for i, g in enumerate(groups):
        by_group.setdefault(g, []).append(i)
    for idxs in by_group.values():
        if len(idxs) < 2:
            continue
        m = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform([norm[i] for i in idxs])
        sim = cosine_similarity(m)
        np.fill_diagonal(sim, 0)
        out[idxs] = sim.max(axis=1)
    return out


# --------------------------------------------------------------------------- features
def text_flags(text: str) -> dict:
    t = normalize_ar(text)
    return {
        "n_chars": len(t), "n_words": len(t.split()),
        "has_contact": int(bool(_PHONE.search(t) or _URL.search(t))),
        "n_insults": sum(w in t.split() or w in t for w in INSULTS),
        "n_accuse": sum(w in t for w in ACCUSE),
        "n_exclaim": text.count("!"),
        "repeat_ratio": 1 - len(set(t.split())) / max(1, len(t.split())),
        "pos_cues": sum(c in t for c in _AR_POS), "neg_cues": sum(c in t for c in _AR_NEG),
    }


NUM_COLS = ["rating", "account_age_days", "reviews_last_24h", "minutes_since_job", "dup_sim", "n_chars", "n_words",
            "has_contact", "n_insults", "n_accuse", "n_exclaim", "repeat_ratio", "pos_cues", "neg_cues",
            "mismatch", "log_minutes", "new_account"]


def numeric_frame(df: pd.DataFrame) -> pd.DataFrame:
    flags = pd.DataFrame([text_flags(t) for t in df["text"]], index=df.index)
    X = pd.concat([df[["rating", "account_age_days", "reviews_last_24h", "minutes_since_job", "dup_sim"]], flags], axis=1)
    # rating/text mismatch: 5 stars with negative cues or 1 star with only positive cues
    X["mismatch"] = ((X["rating"] >= 4) & (X["neg_cues"] > X["pos_cues"])).astype(int) + ((X["rating"] <= 2) & (X["pos_cues"] > X["neg_cues"])).astype(int)
    X["log_minutes"] = np.log1p(X["minutes_since_job"])
    X["new_account"] = (X["account_age_days"] < 7).astype(int)
    return X[NUM_COLS].astype(float)


class ReviewAnalyzer:
    def fit(self, df):
        self.tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True, min_df=3)
        self.scaler = StandardScaler()
        Xt = self.tfidf.fit_transform([normalize_ar(t) for t in df["text"]])
        Xn = self.scaler.fit_transform(numeric_frame(df))
        self.clf = LogisticRegression(max_iter=3000, C=3.0, class_weight="balanced").fit(hstack([Xt, csr_matrix(Xn)]).tocsr(), df["label"])
        return self

    def _X(self, df):
        return hstack([self.tfidf.transform([normalize_ar(t) for t in df["text"]]),
                       csr_matrix(self.scaler.transform(numeric_frame(df)))]).tocsr()

    def predict(self, df):
        return self.clf.predict(self._X(df))

    def predict_proba(self, df):
        return self.clf.predict_proba(self._X(df))

    def baseline_predict(self, df):
        """Rule baseline: insults -> abusive; contact info / duplicate / brand-new account -> fake; else genuine."""
        out = []
        for _, r in df.iterrows():
            f = text_flags(r["text"])
            out.append("abusive" if f["n_insults"] > 0 else
                       "fake" if (f["has_contact"] or r.get("dup_sim", 0) > 0.9 or r.get("account_age_days", 99) < 3) else "genuine")
        return out

    def analyze(self, text, rating=5, account_age_days=100, reviews_last_24h=0, minutes_since_job=600, existing_reviews=None) -> dict:
        dup = 0.0
        if existing_reviews:
            dup = float(near_duplicate_scores([text] + list(existing_reviews), [0] * (1 + len(existing_reviews)))[0])
        row = pd.DataFrame([dict(text=text, rating=rating, account_age_days=account_age_days,
                                 reviews_last_24h=reviews_last_24h, minutes_since_job=minutes_since_job, dup_sim=dup)])
        p = self.predict_proba(row)[0]
        probs = dict(zip(self.clf.classes_, np.round(p, 4)))
        label = max(probs, key=probs.get)
        f = text_flags(text)
        reasons = []
        if f["n_insults"]: reasons.append("يحتوي على ألفاظ مسيئة")
        if f["has_contact"]: reasons.append("يحتوي على رقم تواصل أو رابط ترويجي")
        if dup > 0.85: reasons.append("مشابه جدا لتقييم آخر لنفس الصنايعي")
        if account_age_days < 7: reasons.append("حساب المقيّم جديد جدا")
        if reviews_last_24h >= 3: reasons.append("عدد تقييمات كبير في آخر 24 ساعة")
        if f["repeat_ratio"] > 0.4: reasons.append("تكرار كلمات مبالغ فيه")
        action = {"genuine": "publish", "fake": "hold_for_moderator", "abusive": "hide_and_notify_moderator"}[label]
        if label != "genuine" and probs[label] < 0.6:
            action = "hold_for_moderator"                      # uncertain -> human decides
        return {"label": label, "probabilities": {k: float(v) for k, v in probs.items()},
                "suggested_action": action, "reasons_ar": reasons}

    def save(self, path=MODEL_PATH):
        joblib.dump(self, path)

    @staticmethod
    def load(path=MODEL_PATH):
        return joblib.load(path)


# --------------------------------------------------------------------------- summarisation
def _sentences(text):
    return [s.strip() for s in re.split(r"[.!؟\n،]|\sبس\s|\sو(?=\S{4,}\s\S)", text) if s.strip()]


def summarize_reviews(reviews: list, analyzer: ReviewAnalyzer = None) -> dict:
    """reviews: [{text, rating, label?}] - items labelled fake/abusive (or flagged by analyzer) are excluded."""
    kept = []
    for r in reviews:
        label = r.get("label")
        if label is None and analyzer is not None:
            label = analyzer.analyze(r["text"], rating=r.get("rating", 5), **{k: r[k] for k in ("account_age_days", "reviews_last_24h", "minutes_since_job") if k in r})["label"]
        if label in (None, "genuine"):
            kept.append(r)
    stats = {a: {"pos": 0, "neg": 0} for a in ASPECTS}
    for r in kept:
        for s in _sentences(normalize_ar(r["text"])):
            neg, pos = any(c in s for c in _AR_NEG), any(c in s for c in _AR_POS)
            for a, (_, kws) in ASPECTS.items():
                if any(normalize_ar(k) in s for k in kws):
                    if neg: stats[a]["neg"] += 1
                    elif pos: stats[a]["pos"] += 1
                    break                                   # one aspect per sentence
    ratings = [r["rating"] for r in kept if "rating" in r]
    best = sorted(((v["pos"] - v["neg"], a) for a, v in stats.items() if v["pos"] + v["neg"]), reverse=True)
    praised = [ASPECTS[a][0] for sc, a in best if sc > 0][:2]
    criticised = [ASPECTS[a][0] for sc, a in reversed(best) if sc < 0][:2]
    parts = []
    if ratings: parts.append(f"متوسط التقييم {np.mean(ratings):.1f} من 5 بناءً على {len(kept)} تقييم موثوق.")
    if praised: parts.append("أكتر حاجة بيمدحها العملاء: " + " و".join(praised) + ".")
    if criticised: parts.append("أكتر حاجة بينتقدها العملاء: " + " و".join(criticised) + ".")
    return {"n_total": len(reviews), "n_used": len(kept), "n_excluded": len(reviews) - len(kept),
            "avg_rating": round(float(np.mean(ratings)), 2) if ratings else None,
            "aspects": {ASPECTS[a][0]: v for a, v in stats.items() if v["pos"] + v["neg"]},
            "summary_ar": " ".join(parts) or "لا توجد تقييمات كافية للتلخيص."}
