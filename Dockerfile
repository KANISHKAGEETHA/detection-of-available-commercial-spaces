FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 OMP_THREAD_LIMIT=1 PORT=10000
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-public.txt .
RUN pip install --no-cache-dir -r requirements-public.txt
COPY public_demo.py .
RUN useradd --create-home --uid 10001 demo
USER demo
EXPOSE 10000
CMD ["sh","-c","exec gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 2 --timeout 90 public_demo:app"]
