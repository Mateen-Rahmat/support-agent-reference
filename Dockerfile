FROM python:3.11-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
ARG EXTRAS=""
RUN pip install --no-cache-dir ".${EXTRAS}"

RUN useradd --create-home appuser && mkdir -p /app/data /app/traces && chown -R appuser /app
USER appuser

ENV SUPPORT_DB_PATH=/app/data/commerce.db \
    SUPPORT_TRACE_DIR=/app/traces \
    AEH_PROVIDER=mock
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["uvicorn", "support_agent.api:app", "--host", "0.0.0.0", "--port", "8000"]
