FROM python:3.11-slim-bookworm
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
ENV TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata
COPY requirements.txt requirements-rerank.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-rerank.txt
COPY app app
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
