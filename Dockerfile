ARG PYTHON_VERSION=3.12

FROM node:24-alpine AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm test && npm run build

FROM python:${PYTHON_VERSION}-slim AS base
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

FROM base AS tests
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY pyproject.toml .
COPY panelrepair ./panelrepair
COPY benchmark ./benchmark
COPY tests ./tests
CMD ["sh", "-c", "ruff check . && ruff format --check . && pytest"]

FROM base AS app
COPY panelrepair ./panelrepair
COPY --from=web /web/dist ./web/dist
RUN useradd --system app
USER app
EXPOSE 8000
# Hosts such as Render choose the port through PORT.
CMD ["sh", "-c", "exec uvicorn panelrepair.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
