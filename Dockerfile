FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib FAULTLAB_OFFLINE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p private cwru_lab/data four/normal && touch .deployment && python assemble.py
EXPOSE 8766
CMD ["python","-m","uvicorn","container_server:app","--host","0.0.0.0","--port","8766","--workers","1"]
