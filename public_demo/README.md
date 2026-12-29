# FaultLab V2.0 · Public demo / Render

This separate deployment entry point is deliberately isolated from the desktop and private VPS application. It preserves the V2.0 version and does not activate any legacy account, upload, maintenance, database or DeepSeek endpoints. No API key, personal documents, credentials, original dataset, database or saved model is needed by the public instance.

## Working tools

- Live signal processing: the original `signal_lab/core.py` computes time statistics, FFT and bearing envelope spectra from deterministic synthetic examples.
- Live model diagnosis: the original bearing window feature extractor and a small CPU random forest; separate deterministic synthetic training and test records, plus a third record for each live example. Diesel uses a small process-signal feature vector. Votes are not calibrated probabilities.
- Real TF-IDF retrieval over authored knowledge cards, not paper quotations.
- Local policy-based tool orchestration with actual output hashes, measured execution time and downloadable evidence JSON. No claim of online LLM tool calling.
- Historical aggregate benchmark metrics already committed in V2.0, presented separately from the synthetic live experiments. No independent re-evaluation of those real-data metrics in the public service.

## Deploy a free Render Web Service

Choose the existing private `gl86831146/FaultLab` repository and branch `render-demo`. Select Docker runtime, Free instance ($0/month), root directory blank (repository root), Dockerfile path `./public_demo/Dockerfile`, Docker build context `.`; use `/healthz` for the health check and do not attach any paid disk or database. Disable automatic deployment if possible. No secrets or environment overrides need to be set. The app binds the platform's `PORT` (defaults to 10000). Render supplies the public HTTPS URL. Free services can sleep, have limited memory and usage, and are not a production SLA.

The Dockerfile copies only the public entry point, the original scientific core and two committed historical benchmark JSON files, not the original frontend, credentials or account logic. Public API methods are read-only, inputs bounded; fixed-size computed results cached, a single worker, a one-task concurrency lock. The browser exports evidence locally, not to a shared database. This is a teaching demo, not a multi-tenant research execution service. Do not import the main app in this entry point or enable public unrestricted training/upload or shared DeepSeek credentials.

## Local smoke test

From the repository root in Python 3.12 with dependencies installed:

```sh
python -m public_demo.smoke
python -m public_demo.server
```

Open `http://localhost:10000`. The second command listens on all interfaces for compatibility with Render, so prefer the test client or a loopback-bound Uvicorn for local testing (`python -m uvicorn public_demo.server:app --host 127.0.0.1 --port 10000`).
