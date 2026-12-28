FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 \
    MPLCONFIGDIR=/tmp/mpl OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 FAULTLAB_OFFLINE=1
WORKDIR /opt/faultlab
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt && python -m pip check
COPY src/ ./
RUN python assemble.py && mkdir -p private cwru_lab/data four/normal \
    && touch private/.initialized_volume && chown -R 10001:10001 private
USER 10001:10001
EXPOSE 8766
CMD ["python","-m","uvicorn","container_server:app","--host","0.0.0.0","--port","8766","--workers","1","--no-proxy-headers","--no-access-log"]
