"""Log filter preventing sensitive national IDs or secrets from leaking into logs."""
import logging
import re

_NID_RE = re.compile(r"\b[23]\d{13}\b")
_SECRET_KV_RE = re.compile(
    r"(?i)(password|secret|api_key|id_encryption_key|national_id|token)\s*[:=]\s*['\"]?([^\s,'\"]+)"
)


class SensitiveDataFilter(logging.Filter):
    """Scrubs 14-digit national IDs and sensitive key-value secrets from log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        scrubbed = _NID_RE.sub("[REDACTED_NID]", msg)
        scrubbed = _SECRET_KV_RE.sub(r"\1=[REDACTED]", scrubbed)
        if scrubbed != msg:
            record.msg = scrubbed
            record.args = ()
        return True
