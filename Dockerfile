FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# Threads keep one slow request, such as a bank API call, from blocking others.
ENV GUNICORN_CMD_ARGS="--threads 8"

WORKDIR /app

# Reads receipt photos in English, French and Arabic.
RUN apt-get update && \
    apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-container.txt ./
RUN python -m pip install --no-cache-dir -r requirements-container.txt

RUN groupadd --system --gid 10001 app && useradd --system --uid 10001 --gid 10001 --create-home app

COPY --chown=app:app . .

RUN mkdir -p /app/staticfiles && \
    DJANGO_DEBUG=true DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput && \
    chown -R app:app /app/staticfiles

USER app

EXPOSE 8000

CMD ["gunicorn", "finance_tracker.wsgi:application", "--bind", "0.0.0.0:8000"]
