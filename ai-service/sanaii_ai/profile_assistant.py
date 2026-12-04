"""Module 6 - profile assistant: writes a clear Arabic bio, suggests skills, scores completeness.

Deterministic template engine (works offline, testable) + optional LLM polishing (see llm.py).
"""
from .config import CATEGORIES, SUB_TO_CAT
from .llm import polish

SKILL_SUGGESTIONS = {
    "engine": ["تشخيص اعطال الموتور", "تغيير سيور وزيوت", "صيانة نظام التبريد", "فحص كمبيوتر"],
    "brakes": ["تغيير تيل وطبلون", "ظبط فرامل اليد", "صيانة نظام ABS"],
    "car_electric": ["فحص بطارية ودينامو", "اصلاح السلف", "تشخيص اعطال الكهرباء"],
    "car_ac": ["شحن فريون", "اصلاح كمبروسر", "تنظيف دائرة التكييف"],
    "wiring": ["تمديدات كهربا للشقق", "كشف الماس الكهربائي", "تأسيس كهرباء"],
    "lighting": ["تركيب سبوتات وليد", "تركيب نجف", "تصميم اضاءة"],
    "panel": ["تركيب لوحات وقواطع", "حماية من الحمل الزائد", "تركيب عدادات"],
    "leaks": ["كشف تسريبات", "اصلاح مواسير", "تغيير حنفيات وسيفونات"],
    "drainage": ["تسليك مواسير", "اصلاح بلاعات", "صرف صحي"],
    "heater": ["تركيب سخانات غاز وكهرباء", "صيانة سخانات", "اصلاح تسريب السخان"],
    "furniture": ["تفصيل دواليب ومطابخ", "تصليح اثاث", "تشطيب خشب"],
    "doors": ["تركيب ابواب وشبابيك", "تغيير كوالين", "تعديل وضبط الابواب"],
    "gates": ["بوابات وابواب حديد", "لحام واصلاح", "دهان ضد الصدأ"],
    "railings": ["درابزين سلالم", "حمايات شبابيك", "مظلات حديد"],
    "interior": ["معجون ودهان داخلي", "ورق حائط", "ديكورات دهان"],
    "exterior": ["دهان واجهات", "رش واجهات", "معالجة رطوبة الحوائط"],
    "welding": ["لحام اركون", "لحام كهرباء", "لحام هياكل وخزانات"],
    "machine_maint": ["صيانة دورية لخطوط الانتاج", "اصلاح اعطال الماكينات", "فحص موتورات"],
    "lathe": ["تشغيل مخرطة", "تفريز", "تصنيع قطع غيار"],
}


PERSON_AR = {"mechanics": "ميكانيكي", "electricity": "كهربائي", "plumbing": "سباك", "carpentry": "نجار",
             "blacksmith": "حداد", "painting": "نقاش", "factory": "فني مصانع"}


def _years_phrase(y: int) -> str:
    if y <= 0:
        return "بداية مشواري في المهنة"
    if y == 1:
        return "خبرة سنة"
    if y == 2:
        return "خبرة سنتين"
    return f"خبرة {y} سنة" if y > 10 else f"خبرة {y} سنين"


def completeness(profile: dict) -> dict:
    checks = {"name": (10, "اكتب اسمك الكامل"), "subcategory": (15, "اختار تخصصك بدقة"), "experience_years": (10, "اكتب سنوات خبرتك"),
              "skills": (15, "اضف 3 مهارات على الاقل"), "areas": (10, "حدد المناطق اللي بتخدمها"),
              "portfolio_photos": (20, "ارفع 5 صور من شغل سابق على الاقل"), "certificates": (10, "ارفع شهادات او اثبات خبرة"),
              "bio": (10, "اكتب نبذة عن نفسك")}
    score, tips = 0, []
    for k, (w, tip) in checks.items():
        v = profile.get(k)
        full = (len(v) >= 3 if k == "skills" and v else len(v) >= 5 if k == "portfolio_photos" and v else bool(v))
        part = bool(v) and not full
        score += w if full else (w // 2 if part else 0)
        if not full:
            tips.append(tip)
    return {"completeness": score, "tips_ar": tips}


def generate_profile(profile: dict, use_llm: bool = False) -> dict:
    """Only facts supplied by the craftsman are written into the bio (no invented promises or guarantees)."""
    sub = profile.get("subcategory")
    cat = SUB_TO_CAT.get(sub) or profile.get("category")
    trade_ar = PERSON_AR.get(cat, "صنايعي")
    spec = CATEGORIES[cat]["subs"].get(sub, "") if cat in CATEGORIES else ""
    name = profile.get("name", "").strip()
    years = int(profile.get("experience_years", 0) or 0)
    skills = profile.get("skills") or []
    areas = profile.get("areas") or []
    headline = trade_ar + (f" متخصص في {spec}" if spec else "") + (f" | {_years_phrase(years)}" if years else "")
    bio = f"انا {name}، " if name else "انا "
    bio += trade_ar + (f" متخصص في {spec}" if spec else "") + (f" و{_years_phrase(years)}" if years else "") + "."
    if skills:
        bio += " بشتغل في: " + "، ".join(skills) + "."
    if areas:
        bio += " بخدم مناطق: " + "، ".join(areas) + "."
    polished = polish("اعد كتابة النبذة التالية لصنايعي مصري باللهجة المصرية البسيطة وبشكل مهني ومختصر (٣-٤ جمل) "
                      "بدون اضافة اي معلومات او وعود او ضمانات غير موجودة في النص.", bio) if use_llm else None
    return {"headline_ar": headline, "bio_ar": polished or bio, "bio_source": "llm" if polished else "template",
            "suggested_skills_ar": [x for x in SKILL_SUGGESTIONS.get(sub, []) if x not in skills],
            **completeness({**profile, "bio": bio})}
