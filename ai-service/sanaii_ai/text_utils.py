"""Arabic text normalisation helpers (Modern Standard + Egyptian dialect friendly)."""
import re

_TASHKEEL = re.compile(r"[\u064B-\u0652\u0640]")          # diacritics + tatweel
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_MULTI_SPACE = re.compile(r"\s+")
_REPEAT = re.compile(r"(.)\1{2,}")                         # "جدااااا" -> "جدا"


def to_ascii_digits(text: str) -> str:
    return str(text).translate(_AR_DIGITS)


def normalize_ar(text: str) -> str:
    """Normalise Arabic so spelling variants map to the same tokens."""
    if not text:
        return ""
    t = to_ascii_digits(text)
    t = _TASHKEEL.sub("", t)
    t = re.sub("[إأآٱ]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    t = _REPEAT.sub(r"\1", t)
    t = t.lower()
    t = re.sub(r"[^\w\s%+./:@-]", " ", t)                    # drop emoji / punctuation
    return _MULTI_SPACE.sub(" ", t).strip()


def contains_any(norm_text: str, words) -> bool:
    """True if any word (normalised) occurs in an already-normalised text."""
    return any(normalize_ar(w) in norm_text for w in words)
