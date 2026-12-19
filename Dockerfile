FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /data \
    && chown app:app /data

COPY --chown=app:app src/ ./src/

ENV PYTHONUNBUFFERED=1
ENV DB_PATH=/data/healing_history.db
ENV PORT=5000
ENV WEB_CONCURRENCY=2
ENV GUNICORN_THREADS=4

EXPOSE 5000

USER 10001:10001

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers ${WEB_CONCURRENCY:-2} --threads ${GUNICORN_THREADS:-4} --access-logfile - --error-logfile - src.main:app"]

