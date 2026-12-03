FROM python:3.12.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ src/
COPY configs/ configs/
COPY data/ data/
COPY dashboard/ dashboard/
COPY benchmarks/ benchmarks/
COPY docs/ docs/
COPY graphify-out/ graphify-out/
COPY .streamlit/ .streamlit/

RUN useradd --create-home --uid 10001 app && mkdir -p /app/out && chown app:app /app/out
USER app

# Default: the end-to-end demonstration, which exits. See DEPLOYMENT.md for API and dashboard commands.
EXPOSE 8000 8501
CMD ["python", "-m", "voiceguard", "demo"]
