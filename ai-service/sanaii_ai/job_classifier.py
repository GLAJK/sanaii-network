"""Module 1 - Arabic / Egyptian-dialect job-description assistant.

* classify: text -> sub-category (and its parent category) with confidence
* missing-detail detection: tells the customer what to add (location, urgency, car model, size ...)
* baseline: keyword rules (used for comparison in the evaluation and as a fallback)
"""
import re
import joblib
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from .config import CATEGORIES, CITIES, SUB_TO_CAT, MODEL_DIR
from .text_utils import normalize_ar, contains_any

MODEL_PATH = MODEL_DIR / "job_classifier.joblib"
LOW_CONFIDENCE = 0.40


# ----------------------------------------------------------------------------- baseline
KEYWORDS = {
    "engine": ["موتور", "تسخن", "دخان", "زيت", "سيور"], "brakes": ["فرامل", "تيل", "طبلون"],
    "car_electric": ["بطاريه", "دينامو", "سلف", "تابلوه", "سنترال"], "car_ac": ["تكييف العربيه", "فريون", "كمبروسر"],
    "wiring": ["كابلات", "سلك", "ماس", "فيشه", "بريزه", "خط كهربا"], "lighting": ["سبوت", "نجفه", "لمبه", "اضاءه", "اباجور", "كشاف"],
    "panel": ["كوبلر", "لوحه", "قاطع", "فيوز", "عداد"], "leaks": ["تسريب", "تنقط", "بينقط", "ماسوره", "رطوبه", "سيفون", "يسرب", "بيسرب"],
    "drainage": ["بلاعه", "مسدود", "مجاري", "تسليك", "طافح", "بيطفح", "صرف"], "heater": ["سخان"],
    "furniture": ["دولاب", "سرير", "مطبخ خشب", "ترابيزه", "مكتبه", "انتريه"], "doors": ["باب خشب", "شباك", "كالون", "شيش", "باب"],
    "gates": ["بوابه", "سور حديد", "باب حديد", "باب الحديد"], "railings": ["درابزين", "حمايه حديد", "مظله", "سلم حديد", "شبك حديد"],
    "interior": ["ادهن", "دهان", "معجون", "نقاش", "ورق حائط"], "exterior": ["واجهه", "رش واجهات", "سور الفيلا"],
    "welding": ["لحام", "اركون"], "machine_maint": ["ماكينه", "الكاتر", "خط الانتاج", "ماكينات"], "lathe": ["مخرطه", "خراط", "تفريز", "فريزه"],
}
_KW_NORM = {s: [normalize_ar(w) for w in ws] for s, ws in KEYWORDS.items()}


def keyword_baseline(text: str) -> str:
    """Score = number of matched keywords (longer keyword wins ties). Fallback: 'wiring'."""
    t = normalize_ar(text)
    best, best_score = None, 0.0
    for sub, kws in _KW_NORM.items():
        score = sum(len(k.split()) + 0.1 * len(k) / 10 for k in kws if k in t)
        if score > best_score:
            best, best_score = sub, score
    return best or "wiring"


# ----------------------------------------------------------------------------- ML model
class KeywordHits(BaseEstimator, TransformerMixin):
    """One feature per sub-category = number of lexicon keywords found (domain knowledge as features)."""
    def __init__(self, weight: float = 1.0):
        self.weight = weight

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        rows = [[sum(k in t for k in _KW_NORM[s]) for s in _KW_NORM] for t in X]
        return csr_matrix(np.array(rows, dtype=float) * self.weight)


def build_pipeline(use_lexicon: bool = True) -> Pipeline:
    parts = [
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)),
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
    ]
    if use_lexicon:
        parts.append(("kw", KeywordHits(weight=1.0)))
    return Pipeline([("tfidf", FeatureUnion(parts)), ("clf", LogisticRegression(max_iter=3000, C=12.0))])


class JobClassifier:
    def __init__(self, pipeline: Pipeline = None, use_lexicon: bool = True):
        self.pipe = pipeline
        self.use_lexicon = use_lexicon

    def fit(self, texts, subs):
        self.pipe = build_pipeline(self.use_lexicon).fit([normalize_ar(t) for t in texts], subs)
        return self

    def predict_proba(self, texts):
        return self.pipe.predict_proba([normalize_ar(t) for t in texts])

    def predict(self, texts):
        return list(self.pipe.predict([normalize_ar(t) for t in texts]))

    def predict_category(self, texts):
        return [SUB_TO_CAT[s] for s in self.predict(texts)]

    def save(self, path=MODEL_PATH):
        joblib.dump(self.pipe, path)

    @classmethod
    def load(cls, path=MODEL_PATH):
        return cls(joblib.load(path))

    # ---- high level API used by the web service
    def analyze(self, text: str, top_k: int = 3) -> dict:
        probs = self.predict_proba([text])[0]
        classes = self.pipe.classes_
        order = np.argsort(probs)[::-1][:top_k]
        top = [{"subcategory": classes[i], "category": SUB_TO_CAT[classes[i]],
                "sub_name_ar": CATEGORIES[SUB_TO_CAT[classes[i]]]["subs"][classes[i]],
                "confidence": round(float(probs[i]), 4)} for i in order]
        best = top[0]
        confident = best["confidence"] >= LOW_CONFIDENCE
        missing = detect_missing_details(text, best["category"])
        return {
            "category": best["category"] if confident else None,
            "category_name_ar": CATEGORIES[best["category"]]["ar"] if confident else None,
            "subcategory": best["subcategory"] if confident else None,
            "confidence": best["confidence"],
            "needs_clarification": not confident,
            "alternatives": top,
            "missing_details": missing,
            "extracted": extract_job_features(text),
            "follow_up_questions_ar": ([] if confident else ["ممكن توضحلي المشكلة اكتر؟ هل هي في سيارة ولا شقة ولا مصنع؟"])
                                      + [m["question_ar"] for m in missing],
        }


# ----------------------------------------------------------------------------- slots / extraction
_URGENT = ["ضروري", "مستعجل", "عاجل", "في اسرع وقت", "النهاردة", "حالا", "طوارئ", "بسرعه"]
_NOT_URGENT = ["مش مستعجل", "براحتكم", "الاسبوع"]
_CAR = ["هيونداي", "كيا", "تويوتا", "نيسان", "شيفروليه", "بي ام", "مرسيدس", "فيات", "سكودا", "رينو", "موديل"]
_PLACE = ["شقه", "فيلا", "محل", "مكتب", "مصنع", "ورشه", "عماره"]
_ROOMS = ["حمام", "مطبخ", "سطح", "حوض", "بلكونه", "صاله", "اوضه", "غرفه"]
_DIM = re.compile(r"(\d+\s*(متر|م2|م|سم|cm|m\b))|(متر|سم)")
_COUNT = re.compile(r"\d+\s*(اوض|اوضه|غرف|غرفه|فني|فنيين|عامل|عمال|صنايعيه)")


def extract_job_features(text: str) -> dict:
    t = normalize_ar(text)
    city = next((c for c in CITIES if normalize_ar(c) in t), None)
    urgent = 2 if contains_any(t, _URGENT) else 1
    if contains_any(t, _NOT_URGENT):
        urgent = 0
    nums = [int(x) for x in re.findall(r"\d+", t)]
    size = 1
    if nums and ("اوض" in t or "غرف" in t):
        size = 0 if nums[0] <= 1 else 1 if nums[0] <= 3 else 2
    elif nums and ("متر" in t or "م2" in t):
        size = 0 if nums[0] <= 2 else 1 if nums[0] <= 4 or nums[0] < 60 else 2
        if nums[0] >= 100:
            size = 2
    return {"city": city, "urgency": urgent, "size_level": size}


_SLOT_RULES = {
    "mechanics": ("car_model", lambda t: contains_any(t, _CAR) or re.search(r"20\d\d|19\d\d", t),
                  "ايه نوع العربية وسنة الصنع؟"),
    "electricity": ("place_type", lambda t: contains_any(t, _PLACE), "المكان شقة ولا فيلا ولا محل؟"),
    "plumbing": ("room", lambda t: contains_any(t, _ROOMS), "المشكلة في انهي مكان (حمام / مطبخ / سطح)؟"),
    "carpentry": ("dimensions", lambda t: _DIM.search(t), "ايه المقاسات التقريبية؟"),
    "blacksmith": ("dimensions", lambda t: _DIM.search(t), "ايه المقاسات التقريبية؟"),
    "painting": ("area", lambda t: _COUNT.search(t) or _DIM.search(t), "كام اوضة او المساحة تقريبا؟"),
    "factory": ("workers_or_duration", lambda t: _COUNT.search(t) or "اسبوع" in t or "شهر" in t,
                "محتاجين كام فني ولمدة قد ايه؟"),
}


def detect_missing_details(text: str, category: str) -> list:
    t = normalize_ar(text)
    missing = []
    if not any(normalize_ar(c) in t for c in CITIES) and not re.search(r"\bفي [\u0600-\u06FF]{3,}", t):
        missing.append({"field": "location", "question_ar": "انت في انهي مدينة / منطقة؟"})
    if not contains_any(t, _URGENT + _NOT_URGENT):
        missing.append({"field": "urgency", "question_ar": "الموضوع مستعجل ولا ينفع في وقت تاني؟"})
    if category in _SLOT_RULES:
        name, ok, question = _SLOT_RULES[category]
        if not ok(t):
            missing.append({"field": name, "question_ar": question})
    return missing
