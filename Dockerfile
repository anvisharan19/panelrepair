ARG PYTHON_VERSION=3.12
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
RUN useradd --system app
USER app
EXPOSE 8000
CMD ["uvicorn", "panelrepair.api:app", "--host", "0.0.0.0", "--port", "8000"]
