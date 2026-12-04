"""Run with:  python -m unittest discover -s tests -v     (or `pytest` if installed). Needs trained models."""
import io
import json
import random
import unittest
from datetime import date

import os
os.environ.setdefault("SANAII_ID_SALT", "test-salt-not-secret")

from sanaii_ai.api import create_app
from sanaii_ai.data_ids import make_synthetic_id, render_id_card
from sanaii_ai.id_verify import DuplicateRegistry, consistency_checks, ocr_available, parse_national_id
from sanaii_ai.job_classifier import detect_missing_details, extract_job_features
from sanaii_ai.profile_assistant import generate_profile
from sanaii_ai.text_utils import normalize_ar

TODAY = date(2026, 12, 2)


class TestText(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_ar("الفرامل بتصفّر جداااا ١٢٣"), "الفرامل بتصفر جدا 123")
        self.assertEqual(normalize_ar("مدرسة"), normalize_ar("مدرسه"))


class TestNationalId(unittest.TestCase):
    def test_valid_male_cairo(self):
        r = parse_national_id("29001010100135", TODAY)       # 1990-01-01, Cairo (01), 13th digit odd -> male
        self.assertTrue(r["valid"]); self.assertEqual(r["birth_date"], "1990-01-01")
        self.assertEqual(r["governorate"], "القاهرة"); self.assertEqual(r["gender"], "male"); self.assertEqual(r["age"], 36)

    def test_female_and_arabic_digits(self):
        r = parse_national_id("٢٩٠٠١٠١٠١٠٠١٢٤", TODAY)      # Arabic-Indic digits, 13th digit even -> female
        self.assertTrue(r["valid"]); self.assertEqual(r["gender"], "female")

    def test_rejections(self):
        for bad, err in [("2900101010013", "length_not_14"), ("19001010100135", "bad_century"),
                         ("29013010100135", "invalid_birth_date"), ("29001019900135", "unknown_governorate_code"),
                         ("29002300100135", "invalid_birth_date")]:
            r = parse_national_id(bad, TODAY)
            self.assertFalse(r["valid"], bad); self.assertIn(err, r["errors"], bad)

    def test_future_and_under18(self):
        future = parse_national_id("33001010100135", TODAY)
        self.assertFalse(future["valid"])
        self.assertIn("birth_date_in_future", future["errors"])
        under18 = parse_national_id("31501010100135", TODAY)
        self.assertFalse(under18["valid"])
        self.assertIn("under_18", under18["errors"])

    def test_consistency(self):
        p = parse_national_id("29001010100135", TODAY)
        c = consistency_checks(p, {"birth_date": "1990-01-01", "gender": "male", "governorate": "القاهره"})
        self.assertTrue(all(c.values()))
        c = consistency_checks(p, {"birth_date": "1991-01-01", "gender": "female"})
        self.assertFalse(c["dob_match"]); self.assertFalse(c["gender_match"]); self.assertIsNone(c["governorate_match"])

    def test_synthetic_generator_is_valid(self):
        rng = random.Random(1)
        for _ in range(300):
            self.assertTrue(parse_national_id(make_synthetic_id(rng))["valid"])


class TestDuplicates(unittest.TestCase):
    def test_registry(self):
        reg = DuplicateRegistry()
        reg.add("A1", "29001010100135", "محمد احمد علي", "1990-01-01", "01012345678")
        self.assertTrue(reg.check("29001010100135")["is_duplicate"])
        self.assertFalse(reg.check("29905050100135", "محمد احمد علي", "1991-02-02")["is_duplicate"])   # same name, other birth date
        self.assertTrue(reg.check("29901010100777", "محمد أحمد علي", "1990-01-01")["is_duplicate"])   # same person, new ID typed
        self.assertEqual(reg.check("x", phone="01012345678")["same_phone"], ["A1"])


class TestJobText(unittest.TestCase):
    def test_missing_details(self):
        m = {x["field"] for x in detect_missing_details("الفرامل ضعيفة", "mechanics")}
        self.assertEqual(m, {"location", "urgency", "car_model"})
        m = {x["field"] for x in detect_missing_details("الفرامل ضعيفة في القاهرة ضروري العربية هيونداي 2015", "mechanics")}
        self.assertEqual(m, set())

    def test_extract(self):
        e = extract_job_features("عايز ادهن 5 اوض في المنصورة ضروري")
        self.assertEqual((e["city"], e["urgency"], e["size_level"]), ("المنصورة", 2, 2))


class TestProfile(unittest.TestCase):
    def test_profile_has_only_given_facts(self):
        r = generate_profile({"name": "علي", "subcategory": "heater", "experience_years": 5})
        self.assertIn("سباك", r["bio_ar"]); self.assertNotIn("بلتزم", r["bio_ar"])
        self.assertTrue(r["suggested_skills_ar"]); self.assertLess(r["completeness"], 100)


class TestApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = create_app().test_client()

    def post(self, path, payload):
        r = self.c.post(path, data=json.dumps(payload), content_type="application/json")
        return r.status_code, r.get_json()

    def test_health(self):
        self.assertEqual(self.c.get("/health").get_json()["status"], "ok")

    def test_classify(self):
        s, j = self.post("/classify-job", {"text": "السخان بيسرب مية في الحمام ضروري"})
        self.assertEqual(s, 200); self.assertEqual(j["category"], "plumbing"); self.assertEqual(j["subcategory"], "heater")
        s, j = self.post("/classify-job", {"text": "ازيك عامل ايه"}); self.assertTrue(j["needs_clarification"])
        self.assertEqual(self.post("/classify-job", {})[0], 400)

    def test_match(self):
        cands = [{"craftsman_id": 1, "category": "plumbing", "subcategory": "heater", "city": "القاهرة", "rating": 4.8, "n_reviews": 60,
                  "response_min": 10, "available_now": 1, "verified": 1, "completion_rate": .97},
                 {"craftsman_id": 2, "category": "plumbing", "subcategory": "leaks", "city": "الجيزة", "rating": 3.5, "n_reviews": 3,
                  "response_min": 200, "available_now": 0, "verified": 0, "completion_rate": .7},
                 {"craftsman_id": 3, "category": "carpentry", "subcategory": "doors", "city": "القاهرة", "rating": 5, "n_reviews": 90,
                  "response_min": 5, "available_now": 1, "verified": 1}]
        s, j = self.post("/match", {"job": {"text": "السخان بيسرب مية ضروري في القاهرة"}, "candidates": cands})
        self.assertEqual(s, 200); self.assertEqual([r["craftsman_id"] for r in j["ranking"]], [1, 2, 3])
        s, j = self.post("/match", {"job": {"category": "plumbing", "subcategory": "leaks"}, "candidates": cands})
        self.assertEqual(s, 400)                                       # no location
        far = dict(cands[1], craftsman_id=9, city="اسوان")             # ~680 km away -> dropped by the default 60 km filter
        s, j = self.post("/match", {"job": {"category": "plumbing", "subcategory": "heater", "city": "القاهرة"}, "candidates": cands + [far]})
        self.assertNotIn(9, [r["craftsman_id"] for r in j["ranking"]])
        s, j = self.post("/match", {"job": {"category": "plumbing", "subcategory": "heater", "city": "القاهرة"}, "candidates": cands + [far], "max_distance_km": None})
        self.assertIn(9, [r["craftsman_id"] for r in j["ranking"]])

    def test_company(self):
        cands = [{"craftsman_id": i, "category": "factory", "subcategory": "welding", "city": "القاهرة", "verified": int(i % 2 == 0),
                  "rating": 4 + i / 10, "experience_years": i, "next_available_days": i} for i in range(1, 7)]
        s, j = self.post("/match-company", {"request": {"category": "factory", "subcategory": "welding", "city": "القاهرة",
                                                        "workers_needed": 5, "start_in_days": 3}, "candidates": cands})
        self.assertEqual(s, 200); self.assertEqual(len(j["team"]), 3); self.assertEqual(j["shortfall"], 2)   # only verified ones, only 3 exist

    def test_price(self):
        s, j = self.post("/estimate-price", {"text": "عايز ادهن 4 اوض في القاهرة ضروري"})
        self.assertEqual(s, 200); self.assertEqual(j["subcategory"], "interior"); self.assertLess(j["low"], j["median"]); self.assertLess(j["median"], j["high"])
        s, j2 = self.post("/estimate-price", {"subcategory": "interior", "city": "القاهرة", "urgency": 1, "size_level": 0})
        self.assertLess(j2["median"], j["median"])
        self.assertEqual(self.post("/estimate-price", {"subcategory": "nope"})[0], 400)

    def test_reviews(self):
        _, j = self.post("/analyze-review", {"text": "ده حمار ونصاب", "rating": 1}); self.assertEqual(j["label"], "abusive")
        _, j = self.post("/analyze-review", {"text": "افضل صنايعي في مصر انصح بيه الكل", "rating": 5, "account_age_days": 1, "reviews_last_24h": 6})
        self.assertEqual(j["label"], "fake")
        _, j = self.post("/analyze-review", {"text": "جه في ميعاده والشغل متقن", "rating": 5}); self.assertEqual(j["label"], "genuine")
        s, j = self.post("/summarize-reviews", {"reviews": [{"text": "نضف المكان بعد الشغل", "rating": 5}, {"text": "السعر اعلى من اللي اتفقنا عليه", "rating": 2}]})
        self.assertEqual(s, 200); self.assertEqual(j["n_used"], 2)

    def test_profile_and_validate(self):
        s, j = self.post("/profile-assistant", {"profile": {"name": "علي", "subcategory": "wiring", "experience_years": 10}})
        self.assertEqual(s, 200); self.assertIn("كهربائي", j["headline_ar"])
        nid = "29001010100135"
        s, j = self.post("/validate-national-id", {"national_id": nid})
        self.assertEqual(s, 200)
        self.assertTrue(j["valid"])
        self.assertNotIn("national_id", j)
        self.assertNotIn("serial", j)
        self.assertNotIn(nid, json.dumps(j))

    def test_validate_national_id_rejects_under18(self):
        under18_nid = "31501010100135"
        s, j = self.post("/validate-national-id", {"national_id": under18_nid})
        self.assertEqual(s, 200)
        self.assertFalse(j["valid"])
        self.assertIn("under_18", j["errors"])
        self.assertNotIn("national_id", j)
        self.assertNotIn(under18_nid, json.dumps(j))

    def test_verify_id_never_leaks_id_or_candidates(self):
        from unittest import mock
        from sanaii_ai import id_verify
        nid = "29001010100135"
        form = {"national_id": nid, "full_name": "علي حسن", "birth_date": "1990-01-01", "gender": "male",
                "governorate": "القاهرة", "phone": "01012345678", "experience_years": 5, "proof_docs_count": 2}
        fake_ocr = {"ok": True, "engine": "mock", "national_id": nid, "confidence": 0.99, "candidates": [nid]}
        with mock.patch.object(id_verify, "ocr_national_id", return_value=fake_ocr):
            r = self.c.post("/verify-id", data={"form": json.dumps(form, ensure_ascii=False),
                                                "id_image": (io.BytesIO(b"fake"), "id.jpg"),
                                                "application_id": "APP-SEC-1", "commit": "false"},
                            content_type="multipart/form-data")
        j = r.get_json()
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("national_id", j["parsed_id"])
        self.assertNotIn("national_id", j["ocr"])
        self.assertNotIn("candidates", j["ocr"])
        self.assertNotIn(nid, json.dumps(j))

    def test_unhandled_error_does_not_log_sensitive_payload(self):
        from unittest import mock
        from sanaii_ai import api as api_mod
        app = create_app()
        client = app.test_client()
        secret_nid = "29001010100135"
        with mock.patch.object(api_mod, "parse_national_id", side_effect=RuntimeError(f"boom {secret_nid}")):
            with self.assertLogs(app.logger, level="ERROR") as cm:
                r = client.post("/validate-national-id", data=json.dumps({"national_id": secret_nid}),
                                content_type="application/json")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn(secret_nid, "\n".join(cm.output))
        self.assertNotIn(secret_nid, r.get_data(as_text=True))

    @unittest.skipUnless(ocr_available(), "no OCR engine installed (Tesseract program or EasyOCR)")
    def test_verify_id_with_image(self):
        rng = random.Random(5)
        nid = make_synthetic_id(rng, gender="male", gov="21", dob=date(1992, 3, 14))
        img = render_id_card(nid, rng)
        form = {"national_id": nid, "full_name": "محمود احمد حسن", "birth_date": "1992-03-14", "gender": "male",
                "governorate": "الجيزة", "phone": "01012345678", "experience_years": 8, "proof_docs_count": 3}
        r = self.c.post("/verify-id", data={"form": json.dumps(form, ensure_ascii=False), "id_image": (io.BytesIO(img), "id.jpg"),
                                            "application_id": "T-1", "commit": "false"}, content_type="multipart/form-data")
        j = r.get_json(); self.assertEqual(r.status_code, 200, j)
        self.assertTrue(j["ocr"]["ok"]); self.assertTrue(all(c["passed"] for c in j["checks"] if c["passed"] is not None), j["checks"])
        self.assertGreaterEqual(j["trust"]["trust_score"], 80)
        self.assertNotIn(nid, json.dumps(j))                              # full ID never echoed back
        # mismatching form -> low trust and flagged check
        bad = dict(form, birth_date="1985-01-01", gender="female", governorate="القاهرة")
        r = self.c.post("/verify-id", data=json.dumps(bad), content_type="application/json"); j = r.get_json()
        self.assertFalse(j["consistency"]["dob_match"]); self.assertLessEqual(j["trust"]["trust_score"], 49)
        self.assertTrue(j["trust"]["guard_rails_applied"])

    def test_verify_id_degrades_when_ocr_engine_missing(self):
        from unittest import mock
        from sanaii_ai import id_verify
        rng = random.Random(2)
        nid = make_synthetic_id(rng, gender="male", gov="01", dob=date(1990, 1, 1))
        form = {"national_id": nid, "full_name": "علي حسن", "birth_date": "1990-01-01", "gender": "male",
                "governorate": "القاهرة", "phone": "01012345678", "experience_years": 5, "proof_docs_count": 2}
        with mock.patch.object(id_verify, "_run_ocr", side_effect=id_verify.OcrUnavailable("tesseract missing")):
            r = self.c.post("/verify-id", data={"form": json.dumps(form, ensure_ascii=False),
                                                "id_image": (io.BytesIO(render_id_card(nid, rng)), "id.jpg")},
                            content_type="multipart/form-data")
        j = r.get_json()
        self.assertEqual(r.status_code, 200, j)                          # no crash: the typed ID is still validated
        self.assertFalse(j["ocr"]["ok"]); self.assertEqual(j["ocr"]["error"], "ocr_engine_unavailable")
        self.assertTrue(j["parsed_id"]["valid"]); self.assertIsNotNone(j["trust"])


if __name__ == "__main__":
    unittest.main()
