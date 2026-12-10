FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 curl && rm -rf /var/lib/apt/lists/*

# Install CPU PyTorch wheel first for lean production image, then app dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir \
    fastapi uvicorn[standard] pydantic streamlit plotly \
    pandas numpy pyarrow pyyaml python-dotenv requests holidays \
    scikit-learn joblib "eptr2[allextras]"

COPY config/ config/
COPY src/ src/
COPY models/ models/
COPY reports/ reports/
COPY data/processed/trajectories_dl_test_hist_forecast.npz data/processed/trajectories_dl_test_hist_forecast.npz

EXPOSE 8000 8501

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
