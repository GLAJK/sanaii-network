"""End-to-end demo for the graduation defense (no server needed):  python demo.py"""
import json
import random
import sys

from datetime import date

sys.stdout.reconfigure(encoding="utf-8")        # Arabic output on Windows consoles

from sanaii_ai.data_ids import make_synthetic_id, render_id_card
from sanaii_ai.data_matching import generate_craftsmen
from sanaii_ai.id_verify import DuplicateRegistry, TrustScorer, verify_application
from sanaii_ai.job_classifier import JobClassifier
from sanaii_ai.matching import JOB_MODEL_PATH, Ranker, rank_for_job
from sanaii_ai.price import PriceEstimator
from sanaii_ai.reviews import ReviewAnalyzer, summarize_reviews


def show(title, obj):
    print(f"\n=== {title} ===")
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


text = "السلام عليكم السخان بيسرب مية في الحمام وعايز حد ضروري في القاهرة"
print("Customer posts:", text)

a = JobClassifier.load().analyze(text)
show("1) Job-description assistant", {k: a[k] for k in ("category", "subcategory", "confidence", "missing_details", "extracted")})

est = PriceEstimator.load().estimate(a["subcategory"], a["extracted"]["city"], a["extracted"]["urgency"], a["extracted"]["size_level"])
show("2) Price range", est)

pool = generate_craftsmen(300, seed=99)
cands = pool[(pool.category == a["category"])].head(12).to_dict("records")
job = {"category": a["category"], "subcategory": a["subcategory"], "city": a["extracted"]["city"], "urgency": a["extracted"]["urgency"]}
from sanaii_ai.config import CITIES
job["lat"], job["lon"] = CITIES[job["city"]][:2]
rk = rank_for_job(Ranker.load(JOB_MODEL_PATH), job, cands, top_n=3)
show("3) Smart matching - top 3", rk)

rng = random.Random(3)
nid = make_synthetic_id(rng, gender="male", gov="21", dob=date(1990, 5, 20))
form = {"national_id": nid, "full_name": "احمد محمود حسن", "birth_date": "1990-05-20", "gender": "male",
        "governorate": "الجيزة", "phone": "01011112222", "experience_years": 9, "proof_docs_count": 3}
res = verify_application(form, render_id_card(nid, rng), TrustScorer.load(), DuplicateRegistry())
show("4) Application verification (Sub-Admin view)", {"ocr_ok": res["ocr"]["ok"], "checks": res["checks"], "trust": res["trust"]})

ra = ReviewAnalyzer.load()
for t, kw in [("جه في ميعاده والشغل متقن", {}), ("افضل صنايعي في مصر انصح بيه الكل", {"account_age_days": 1, "reviews_last_24h": 6}), ("ده حمار ونصاب", {"rating": 1})]:
    show(f"5) Review: {t}", ra.analyze(t, **kw))
show("6) Review summary", summarize_reviews([{"text": "نضف المكان بعد الشغل", "rating": 5}, {"text": "اتاخر ساعتين عن الميعاد", "rating": 3},
                                            {"text": "السعر كان مناسب", "rating": 5}], ra))
