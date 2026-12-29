FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 FAULTLAB_OFFLINE=1
COPY public_demo/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
# Only these source assets enter the image. No originals, credentials or database.
COPY signal_lab/__init__.py signal_lab/core.py ./signal_lab/
COPY experiment_v2.py ./
COPY public_demo/__init__.py public_demo/server.py public_demo/index.html ./public_demo/
COPY cwru_lab/benchmark.json ./cwru_lab/
COPY diesel_lab/metrics.json ./diesel_lab/
RUN useradd -m -u 10001 demo
USER demo
EXPOSE 10000
CMD ["python", "-m", "public_demo.server"]
