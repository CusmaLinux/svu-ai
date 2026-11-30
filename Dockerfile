FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HUB_OFFLINE=1 \
    TOKENIZERS_PARALLELISM=false \
    OMP_NUM_THREADS=2 \
    SVU_MODEL_DIR=/model

WORKDIR /app
COPY requirements-inference.txt ./
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0' \
    && python -m pip install --no-cache-dir -r requirements-inference.txt \
    && python -c 'import torch; assert torch.version.cuda is None and torch.version.hip is None'

COPY api/*.py ./api/
COPY pipeline/base_compartida/config.py pipeline/base_compartida/preprocessing.py pipeline/base_compartida/inferencia_transformer.py ./pipeline/base_compartida/
COPY resultados_v6/real/*_metricas_reales.json ./resultados_v6/real/

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "api.app:app", "--host", "0.0.0.0", "--port", "8000"]
