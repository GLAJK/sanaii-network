"""Module 3 - application verification support (decision *support*, never auto-approval).

Pipeline:  ID image --OCR--> 14-digit number --parse/validate--> consistency with the form
           --> duplicate check (hashed) --> trust score (+ reason codes) --> recommendation for the Sub-Admin.

Egyptian national ID (14 digits):  C YYMMDD GG SSSS K
  C  = century (2 -> 1900-1999, 3 -> 2000-2099)    YYMMDD = birth date
  GG = governorate code                           SSSS   = serial; the 13th digit is odd for males, even for females
  K  = last digit. NOTE: its algorithm is not publicly documented, so it is NOT validated here.
"""
import hashlib
import json
import os
import re
import warnings
from collections import Counter
from contextlib import contextmanager
from datetime import date
from difflib import SequenceMatcher

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from .config import GOVERNORATES, MODEL_DIR, SEED
from .text_utils import normalize_ar, to_ascii_digits

TRUST_MODEL_PATH = MODEL_DIR / "trust_model.joblib"
PHONE_RE = re.compile(r"^01[0125]\d{8}$")


# --------------------------------------------------------------------------- parsing & validation
def parse_national_id(raw: str, today: date = None) -> dict:
    """Parse + validate a 14-digit Egyptian national ID. Returns fields and a list of failed checks."""
    today = today or date.today()
    nid = re.sub(r"\D", "", to_ascii_digits(raw or ""))
    res = {"national_id": nid, "valid": False, "errors": []}
    if len(nid) != 14:
        res["errors"].append("length_not_14")
        return res
    century, yy, mm, dd, gov, serial = nid[0], int(nid[1:3]), int(nid[3:5]), int(nid[5:7]), nid[7:9], nid[9:13]
    if century not in "23":
        res["errors"].append("bad_century")
        return res
    year = (1900 if century == "2" else 2000) + yy
    try:
        dob = date(year, mm, dd)
    except ValueError:
        res["errors"].append("invalid_birth_date")
        return res
    if dob > today:
        res["errors"].append("birth_date_in_future")
    if gov not in GOVERNORATES:
        res["errors"].append("unknown_governorate_code")
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    if age < 18:
        res["errors"].append("under_18")
    res.update(birth_date=dob.isoformat(), age=age, governorate_code=gov, governorate=GOVERNORATES.get(gov),
               gender="male" if int(nid[12]) % 2 == 1 else "female", serial=serial)
    res["valid"] = not any(
        e in res["errors"] for e in ("birth_date_in_future", "unknown_governorate_code", "under_18")
    )
    return res


def consistency_checks(parsed: dict, form: dict) -> dict:
    """Compare what the ID says with what the applicant typed. Missing form fields are skipped (None)."""
    out = {}
    if not parsed.get("birth_date"):
        return {"dob_match": None, "gender_match": None, "governorate_match": None}
    out["dob_match"] = (form.get("birth_date") == parsed["birth_date"]) if form.get("birth_date") else None
    out["gender_match"] = (form["gender"].lower() == parsed["gender"]) if form.get("gender") else None
    if form.get("governorate"):
        out["governorate_match"] = normalize_ar(form["governorate"]) == normalize_ar(parsed["governorate"] or "")
    else:
        out["governorate_match"] = None
    return out


# --------------------------------------------------------------------------- OCR
_DIGIT_RUN = re.compile(r"\d{14}")


def preprocess_variants(img_bgr):
    """A few cheap pre-processing variants; OCR runs on each and results are voted."""
    import cv2
    g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    if g.shape[1] > 1400:                                           # keep OCR fast on big phone photos
        g = cv2.resize(g, None, fx=1400 / g.shape[1], fy=1400 / g.shape[1], interpolation=cv2.INTER_AREA)
    return [g, cv2.threshold(cv2.GaussianBlur(g, (3, 3), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]]


def _candidates_from_text(text: str):
    """All 14-digit windows found in the OCR text (per line first, then whole text as a fallback)."""
    t = to_ascii_digits(text)
    runs = [re.sub(r"\D", "", ln) for ln in t.splitlines()]
    runs = [r for r in runs if len(r) >= 14] or [re.sub(r"\D", "", t)]
    found = []
    for r in runs:
        found += [r[i:i + 14] for i in range(0, len(r) - 13)] if len(r) >= 14 else []
    valid = [c for c in found if parse_national_id(c)["valid"]]
    return valid or found[:3]


class OcrUnavailable(RuntimeError):
    """No OCR engine could be started (e.g. the Tesseract program is not installed / not on PATH)."""


_INSTALL_HINT = ("Tesseract program not found. Install it - Fedora: sudo dnf install tesseract | Debian/Ubuntu: sudo apt install "
                 "tesseract-ocr | Windows: UB Mannheim installer, then set TESSERACT_CMD in .env to the full path of tesseract.exe.")


def _tesseract():
    """Import pytesseract, apply TESSERACT_CMD and check that the program actually runs."""
    try:
        import pytesseract
    except ImportError as e:
        raise OcrUnavailable("pytesseract is not installed (pip install -r requirements.txt)") from e
    if os.environ.get("TESSERACT_CMD"):                                       # e.g. C:\\Program Files\\Tesseract-OCR\\tesseract.exe
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
    try:
        langs = pytesseract.get_languages(config="")
    except (pytesseract.TesseractNotFoundError, FileNotFoundError, OSError) as e:
        raise OcrUnavailable(_INSTALL_HINT) from e
    return pytesseract, langs


def ocr_available() -> bool:
    """True if an OCR engine can run on this machine (EasyOCR installed, or the Tesseract program found)."""
    try:
        import easyocr  # noqa: F401
        return True
    except ImportError:
        pass
    try:
        _tesseract()
        return True
    except OcrUnavailable:
        return False


def _run_ocr(img):
    """Return (votes, engine). Raises OcrUnavailable when no engine can start."""
    votes = Counter()
    try:
        import easyocr                                                       # best for Arabic-Indic digits
    except ImportError:
        easyocr = None
    if easyocr is not None:
        reader = _get_easyocr(easyocr)
        for v in preprocess_variants(img):
            txt = "\n".join(reader.readtext(v, detail=0, allowlist="0123456789٠١٢٣٤٥٦٧٨٩"))
            votes.update(_candidates_from_text(txt))
        return votes, "easyocr"
    pytesseract, langs = _tesseract()
    cfg = "--psm {} -c tessedit_char_whitelist=0123456789٠١٢٣٤٥٦٧٨٩ "
    for v in preprocess_variants(img):
        for psm in (6, 11):
            votes.update(_candidates_from_text(pytesseract.image_to_string(v, lang="eng", config=cfg.format(psm))))
        if "ara" in langs:
            votes.update(_candidates_from_text(pytesseract.image_to_string(v, lang="ara", config=cfg.format(6))))
    return votes, "tesseract"


def ocr_national_id(image_bytes: bytes) -> dict:
    """Extract the 14-digit number from an ID photo. Never raises: returns {"ok": False, "error": ...} on failure.
    Engines: EasyOCR (if installed) else Tesseract."""
    import cv2
    img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"ok": False, "error": "unreadable_image", "candidates": []}
    try:
        votes, engine = _run_ocr(img)
    except OcrUnavailable as e:
        return {"ok": False, "error": "ocr_engine_unavailable", "detail": str(e), "candidates": []}
    if not votes:
        return {"ok": False, "engine": engine, "error": "no_14_digit_number_found", "candidates": []}
    ranked = votes.most_common()
    best, n = ranked[0]
    # prefer candidates that are structurally valid IDs when counts tie / are close
    valid = [(c, k) for c, k in ranked if parse_national_id(c)["valid"]]
    if valid and (not parse_national_id(best)["valid"]):
        best, n = valid[0]
    return {"ok": True, "engine": engine, "national_id": best, "confidence": round(n / sum(votes.values()), 2),
            "candidates": [c for c, _ in ranked[:3]]}


_EASY = None


def _get_easyocr(easyocr):
    global _EASY
    if _EASY is None:
        _EASY = easyocr.Reader(["ar", "en"], gpu=False)
    return _EASY


# --------------------------------------------------------------------------- duplicates
_SALT_WARNED = []


def _hash_id(nid: str) -> str:
    salt = os.environ.get("SANAII_ID_SALT")
    if not salt:
        if not _SALT_WARNED:
            _SALT_WARNED.append(1)
            warnings.warn("SANAII_ID_SALT is not set - using an insecure development salt. Set it in production (.env.example).", stacklevel=2)
        salt = "dev-salt-change-me"
    return hashlib.sha256((salt + nid).encode()).hexdigest()


def _name_sim(a: str, b: str) -> float:
    a, b = normalize_ar(a), normalize_ar(b)
    sa, sb = set(a.split()), set(b.split())
    jac = len(sa & sb) / max(1, len(sa | sb))
    return max(SequenceMatcher(None, a, b).ratio(), jac)


def _phone_digits(phone) -> str:
    return re.sub(r"\D", "", to_ascii_digits(phone or ""))


def _person_key(name, birth_date):
    """Normalised, word-order-independent name + birth date (None if either is missing)."""
    tokens = sorted(normalize_ar(name or "").split())
    return f"person:{' '.join(tokens)}|{birth_date}" if tokens and birth_date else None


class DuplicateRegistry:
    """Duplicate detection that stores ONLY salted hashes: of the national ID, of the phone number and of the
    normalised name + birth date. No plaintext personal data is kept.

    Safe with several gunicorn workers: every operation re-reads the file, and writes are file-locked and atomic.
    Trade-off of hashing: the name match is exact after Arabic normalisation (alef/ya/ta variants, word order ignored),
    not fuzzy. The back end's own unique constraint on the national ID stays the authoritative duplicate check."""

    def __init__(self, path=None):
        self.path = str(path) if path else None
        self._mem = []                                     # used when no file path is given (tests / demo)

    # ---- storage ----
    @property
    def records(self) -> list:
        return self._load()

    def _load(self) -> list:
        if not self.path:
            return list(self._mem)
        try:
            with open(self.path, encoding="utf-8") as f:
                recs = json.load(f)
        except FileNotFoundError:
            return []
        except json.JSONDecodeError as e:                   # fail loudly: silently resetting would drop every duplicate
            raise ValueError("duplicate registry file is corrupt") from e
        return [self._upgrade_legacy(r) for r in recs]

    @staticmethod
    def _upgrade_legacy(r: dict) -> dict:
        """Early versions stored name / birth_date / phone in plaintext: convert to hashes and drop them."""
        if "name" in r or "phone" in r or "birth_date" in r:
            key = _person_key(r.get("name"), r.get("birth_date"))
            r = {"application_id": r["application_id"], "id_hash": r["id_hash"],
                 "person_hash": _hash_id(key) if key else None,
                 "phone_hash": _hash_id("phone:" + _phone_digits(r["phone"])) if _phone_digits(r.get("phone")) else None}
        return r

    def _save(self, recs: list) -> None:
        if not self.path:
            self._mem = recs
            return
        tmp = f"{self.path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(recs, f, ensure_ascii=False)
        os.replace(tmp, self.path)                          # atomic: readers never see a half-written file

    @contextmanager
    def _locked(self):
        if not self.path:
            yield
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path + ".lock", "a+") as lock:
            try:
                import fcntl                                # Linux/macOS/Docker; on Windows (dev only) there is no lock
                fcntl.flock(lock, fcntl.LOCK_EX)
            except ImportError:
                fcntl = None
            try:
                yield
            finally:
                if fcntl:
                    fcntl.flock(lock, fcntl.LOCK_UN)

    # ---- public API ----
    def check(self, nid: str, name: str = "", birth_date: str = None, phone: str = None,
              ignore_application_id: str = None) -> dict:
        """ignore_application_id: skip that application's own record (re-verification / retried request)."""
        recs = [r for r in self._load() if r["application_id"] != ignore_application_id]
        h = _hash_id(nid) if nid else None
        key = _person_key(name, birth_date)
        ph = _phone_digits(phone)
        exact = [r["application_id"] for r in recs if h and r["id_hash"] == h]
        phone_hit = [r["application_id"] for r in recs if ph and r.get("phone_hash") == _hash_id("phone:" + ph)]
        same_person = [r["application_id"] for r in recs if key and r.get("person_hash") == _hash_id(key)]
        return {"is_duplicate": bool(exact or same_person), "exact_id_match": exact, "same_phone": phone_hit,
                "same_name_and_birthdate": same_person}

    def add(self, application_id, nid, name="", birth_date=None, phone=None):
        """Idempotent per application_id: adding the same application twice keeps a single record."""
        key, ph = _person_key(name, birth_date), _phone_digits(phone)
        rec = {"application_id": application_id, "id_hash": _hash_id(nid),
               "person_hash": _hash_id(key) if key else None,
               "phone_hash": _hash_id("phone:" + ph) if ph else None}
        with self._locked():
            recs = [r for r in self._load() if r["application_id"] != application_id]
            recs.append(rec)
            self._save(recs)


# --------------------------------------------------------------------------- trust score
TRUST_FEATURES = ["id_valid", "id_matches_ocr", "ocr_confidence", "dob_match", "gender_match", "governorate_match",
                  "name_similarity", "duplicate_flag", "phone_valid", "proof_docs", "experience_years", "age_ok"]
REASON_AR = {   # feature: (text when it helps the score, text when it hurts the score)
    "id_valid": ("الرقم القومي سليم الشكل", "الرقم القومي غير سليم"),
    "id_matches_ocr": ("الرقم المكتوب يطابق الرقم المقروء من الصورة", "الرقم المكتوب لا يطابق صورة البطاقة"),
    "ocr_confidence": ("صورة البطاقة واضحة", "صورة البطاقة غير واضحة"),
    "dob_match": ("تاريخ الميلاد مطابق", "تاريخ الميلاد غير مطابق"), "gender_match": ("النوع مطابق", "النوع غير مطابق"),
    "governorate_match": ("المحافظة مطابقة", "المحافظة غير مطابقة"), "name_similarity": ("الاسم متطابق", "الاسم غير متطابق"),
    "duplicate_flag": ("لا يوجد طلب مكرر", "طلب مكرر محتمل"), "phone_valid": ("رقم الموبايل صحيح", "رقم الموبايل غير صحيح"),
    "proof_docs": ("مستندات كافية لإثبات الخبرة", "مستندات إثبات الخبرة قليلة"),
    "experience_years": ("سنوات خبرة جيدة", "سنوات الخبرة قليلة"), "age_ok": ("السن مناسب (18+)", "السن غير مناسب")}


def generate_trust_data(n=5000, seed=SEED) -> pd.DataFrame:
    """Synthetic applications; label = hidden rule (+ noise) for 'reviewer would approve'."""
    rng = np.random.default_rng(seed)
    b = lambda p: (rng.random(n) < p).astype(float)
    d = pd.DataFrame({
        "id_valid": b(.94), "id_matches_ocr": b(.9), "ocr_confidence": np.clip(rng.normal(.8, .2, n), 0, 1),
        "dob_match": b(.93), "gender_match": b(.95), "governorate_match": b(.88),
        "name_similarity": np.clip(rng.normal(.92, .12, n), 0, 1), "duplicate_flag": b(.04),
        "phone_valid": b(.96), "proof_docs": rng.integers(0, 5, n).astype(float),
        "experience_years": np.clip(rng.gamma(3, 3, n), 0, 40), "age_ok": b(.97)})
    u = (-2.0 + 2.2 * d.id_valid + 1.2 * d.id_matches_ocr + 0.8 * d.ocr_confidence + 0.9 * d.dob_match
         + 0.4 * d.gender_match + 0.3 * d.governorate_match + 1.5 * d.name_similarity - 3.5 * d.duplicate_flag
         + 0.5 * d.phone_valid + 0.45 * d.proof_docs + 0.04 * np.minimum(d.experience_years, 15) + 1.0 * d.age_ok)
    d["approved"] = (u + rng.normal(0, 1.0, n) > 5.2).astype(int)
    return d


class TrustScorer:
    def fit(self, df):
        self.clf = LogisticRegression(max_iter=2000, C=1.0).fit(self._X(df), df["approved"])
        self.mu_ = df[TRUST_FEATURES].mean()
        return self

    @staticmethod
    def _X(df):
        X = df[TRUST_FEATURES].copy()
        X["experience_years"] = np.minimum(X["experience_years"], 15) / 15
        X["proof_docs"] = X["proof_docs"] / 4
        return X

    def score(self, row: dict) -> dict:
        df = pd.DataFrame([row])[TRUST_FEATURES]
        p = float(self.clf.predict_proba(self._X(df))[0, 1])
        contrib = (self.clf.coef_[0] * (self._X(df).iloc[0] - self._X(pd.DataFrame([self.mu_])).iloc[0]).values)
        order = np.argsort(contrib)
        neg = [REASON_AR[TRUST_FEATURES[i]][1] for i in order[:3] if contrib[i] < -0.15]
        pos = [REASON_AR[TRUST_FEATURES[i]][0] for i in order[::-1][:3] if contrib[i] > 0.15]
        score = round(p * 100)
        # guard-rails: hard red flags can never be outweighed by the learned score
        n_mismatch = sum(row[k] == 0 for k in ("dob_match", "gender_match", "governorate_match"))
        caps = []
        if row["id_valid"] == 0:
            score, caps = min(score, 30), caps + ["الرقم القومي غير سليم"]
        if row["duplicate_flag"] == 1:
            score, caps = min(score, 30), caps + ["طلب مكرر محتمل (نفس الرقم القومي او نفس الاسم وتاريخ الميلاد)"]
        if n_mismatch >= 2:
            score, caps = min(score, 49), caps + ["اكتر من بيان مكتوب لا يطابق الرقم القومي"]
        elif n_mismatch == 1:
            score, caps = min(score, 79), caps + ["بيان مكتوب لا يطابق الرقم القومي"]
        neg = caps + [r for r in neg if r not in caps]
        rec = "recommend_approve" if score >= 80 else "manual_review" if score >= 50 else "recommend_reject_or_request_more_documents"
        return {"trust_score": score, "recommendation": rec, "positive_factors_ar": pos, "risk_factors_ar": neg[:4],
                "guard_rails_applied": bool(caps)}

    def evaluate(self, df) -> dict:
        p = self.clf.predict_proba(self._X(df))[:, 1]
        y = df["approved"].values
        pred = p >= .5
        band_hi, band_lo = p >= .8, p < .5
        return {"AUC": round(roc_auc_score(y, p), 4), "accuracy@0.5": round(float((pred == y).mean()), 4),
                "share_auto_recommend_approve(>=80)": round(float(band_hi.mean()), 3),
                "precision_in_approve_band": round(float(y[band_hi].mean()), 4) if band_hi.any() else None,
                "share_manual_review(50-80)": round(float((~band_hi & ~band_lo).mean()), 3),
                "share_recommend_reject(<50)": round(float(band_lo.mean()), 3)}

    def save(self, path=TRUST_MODEL_PATH):
        joblib.dump(self, path)

    @staticmethod
    def load(path=TRUST_MODEL_PATH):
        return joblib.load(path)


# --------------------------------------------------------------------------- orchestration
def verify_application(form: dict, id_image: bytes = None, scorer: TrustScorer = None,
                       registry: DuplicateRegistry = None, today: date = None, ignore_application_id: str = None) -> dict:
    """form keys: national_id, full_name, birth_date (YYYY-MM-DD), gender, governorate, phone,
    experience_years, proof_docs_count, id_name_on_card (optional)."""
    ocr = ocr_national_id(id_image) if id_image else {"ok": False, "error": "no_image_provided", "candidates": []}
    typed = parse_national_id(form.get("national_id", ""), today)
    nid = typed["national_id"] if len(typed["national_id"]) == 14 else (ocr.get("national_id") or typed["national_id"])
    parsed = parse_national_id(nid, today)
    cons = consistency_checks(parsed, form)
    dup = registry.check(nid, form.get("full_name", ""), parsed.get("birth_date"), form.get("phone"), ignore_application_id) if registry else \
        {"is_duplicate": False, "exact_id_match": [], "same_phone": [], "same_name_and_birthdate": []}
    one = lambda v, default=1.0: default if v is None else float(bool(v))
    row = {
        "id_valid": float(parsed["valid"]),
        "id_matches_ocr": float(ocr.get("ok") and ocr.get("national_id") == typed["national_id"]) if ocr.get("ok") else 0.5,
        "ocr_confidence": float(ocr.get("confidence", 0.5)) if ocr.get("ok") else 0.5,
        "dob_match": one(cons["dob_match"]), "gender_match": one(cons["gender_match"]), "governorate_match": one(cons["governorate_match"]),
        "name_similarity": float(_name_sim(form["full_name"], form["id_name_on_card"])) if form.get("id_name_on_card") else 0.9,
        "duplicate_flag": float(dup["is_duplicate"]),
        "phone_valid": float(bool(PHONE_RE.match(to_ascii_digits(form.get("phone", ""))))),
        "proof_docs": float(form.get("proof_docs_count", 0)),
        "experience_years": float(form.get("experience_years", 0)),
        "age_ok": float(parsed.get("age", 0) >= 18),
    }
    trust = scorer.score(row) if scorer else None
    checks = [{"check": k, "passed": v} for k, v in cons.items() if v is not None]
    checks.insert(0, {"check": "national_id_format_valid", "passed": parsed["valid"], "errors": parsed["errors"]})
    checks.append({"check": "id_number_matches_image", "passed": bool(row["id_matches_ocr"] == 1.0) if ocr.get("ok") else None})
    checks.append({"check": "no_duplicate_application", "passed": not dup["is_duplicate"]})
    checks.append({"check": "phone_format_valid", "passed": bool(row["phone_valid"])})
    return {"parsed_id": {k: v for k, v in parsed.items() if k not in ("serial",)}, "ocr": ocr, "consistency": cons,
            "duplicate": dup, "checks": checks, "features": row, "trust": trust,
            "note": "Decision support only: the Sub-Admin makes the final decision."}
