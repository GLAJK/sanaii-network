"""Shared constants: trade taxonomy, cities, governorate codes, paths."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: Path) -> None:
    """Tiny .env reader (KEY=VALUE per line; real environment variables win). Keeps the project dependency-free."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        val = val.strip().strip('"').strip("'")
        if val:                                    # empty values (e.g. ANTHROPIC_API_KEY=) stay unset
            os.environ.setdefault(key.strip(), val)


load_env_file(ROOT / ".env")
DATA_DIR = ROOT / "data"
MODEL_DIR = ROOT / "models"
REPORT_DIR = ROOT / "reports"
for _d in (DATA_DIR, MODEL_DIR, REPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# SQL Server (SSMS) scripts owned by the Data team, in the repo-level data/ folder (outside ai-service/).
# Run the schema first, then the seed rows.
PROJECT_DATA_DIR = ROOT.parent / "data"
SQL_SCHEMA_FILE = PROJECT_DATA_DIR / "Ssms_sani_source.sql"   # CREATE SCHEMA / CREATE TABLE
SQL_SEED_FILE = PROJECT_DATA_DIR / "SQL_Data_Row.sql"         # synthetic seed rows (cities, categories, people)

SEED = 42

# ---------------------------------------------------------------------------
# Trade taxonomy: category -> {subcategory_id: arabic_name}
# (The main Admin defines categories in the real platform; this is the seed set.)
# ---------------------------------------------------------------------------
CATEGORIES = {
    "mechanics":   {"ar": "ميكانيكا",  "subs": {
        "engine": "صيانة موتور", "brakes": "فرامل", "car_electric": "كهرباء سيارات", "car_ac": "تكييف سيارات"}},
    "electricity": {"ar": "كهرباء",    "subs": {
        "wiring": "تمديدات وكابلات", "lighting": "إضاءة", "panel": "لوحات وقواطع"}},
    "plumbing":    {"ar": "سباكة",     "subs": {
        "leaks": "تسريبات", "drainage": "صرف وتسليك", "heater": "سخانات"}},
    "carpentry":   {"ar": "نجارة",     "subs": {
        "furniture": "أثاث ومطابخ", "doors": "أبواب وشبابيك"}},
    "blacksmith":  {"ar": "حدادة",     "subs": {
        "gates": "بوابات وأبواب حديد", "railings": "درابزين وحماية"}},
    "painting":    {"ar": "نقاشة",     "subs": {
        "interior": "دهان داخلي", "exterior": "دهان واجهات"}},
    "factory":     {"ar": "أعمال مصانع", "subs": {
        "welding": "لحام صناعي", "machine_maint": "صيانة ماكينات", "lathe": "مخارط وتشغيل"}},
}
SUB_TO_CAT = {s: c for c, v in CATEGORIES.items() for s in v["subs"]}
ALL_SUBS = list(SUB_TO_CAT)
ALL_CATS = list(CATEGORIES)

# ---------------------------------------------------------------------------
# Cities: name -> (lat, lon, price multiplier)
# ---------------------------------------------------------------------------
CITIES = {
    "القاهرة":   (30.0444, 31.2357, 1.15),
    "الجيزة":    (30.0131, 31.2089, 1.10),
    "6 اكتوبر":  (29.9285, 30.9188, 1.10),
    "الاسكندرية": (31.2001, 29.9187, 1.05),
    "المنصورة":  (31.0409, 31.3785, 0.90),
    "طنطا":      (30.7865, 31.0004, 0.85),
    "الزقازيق":  (30.5877, 31.5020, 0.85),
    "اسيوط":     (27.1809, 31.1837, 0.75),
    "اسوان":     (24.0889, 32.8998, 0.75),
}

# Egyptian national-ID governorate codes (digits 8-9)
GOVERNORATES = {
    "01": "القاهرة", "02": "الاسكندرية", "03": "بورسعيد", "04": "السويس",
    "11": "دمياط", "12": "الدقهلية", "13": "الشرقية", "14": "القليوبية",
    "15": "كفر الشيخ", "16": "الغربية", "17": "المنوفية", "18": "البحيرة",
    "19": "الاسماعيلية", "21": "الجيزة", "22": "بني سويف", "23": "الفيوم",
    "24": "المنيا", "25": "اسيوط", "26": "سوهاج", "27": "قنا", "28": "اسوان",
    "29": "الاقصر", "31": "البحر الاحمر", "32": "الوادي الجديد", "33": "مطروح",
    "34": "شمال سيناء", "35": "جنوب سيناء", "88": "مولود بالخارج",
}
