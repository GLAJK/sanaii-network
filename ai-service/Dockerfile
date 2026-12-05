FROM python:3.12-slim

# Tesseract for the ID-card OCR; libglib for OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY . .
# Train at build time so the image is self-contained (synthetic data, ~1-2 min)
RUN python -m sanaii_ai.train_all --fast

# /app/registry is the mount point of the duplicate-registry volume: it must exist and belong to appuser,
# otherwise a freshly created named volume is root-owned and the non-root user cannot write to it.
RUN useradd -m appuser && mkdir -p /app/registry && chown -R appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health')" || exit 1
CMD ["gunicorn", "-w", "2", "-b", "0.0.0.0:8000", "sanaii_ai.api:create_app()"]
