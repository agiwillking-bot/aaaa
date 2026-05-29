# TWSE Stock Volume API

This project lets a custom GPT call a public API to query real TWSE data by stock code.

## Local Run

```powershell
& 'C:\Users\HP\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' app.py
```

Open:

```text
http://localhost:8000/stock/2330
```

## Deploy

Use any Python web host such as Render, Railway, Replit, Google Cloud, or Azure.

Suggested start command:

```text
gunicorn app:app
```

After deployment, edit `openapi.yaml` and replace:

```text
https://YOUR-DEPLOYED-DOMAIN
```

with your real API URL.

## ChatGPT Action

In your custom GPT:

1. Open Configure.
2. Add Actions.
3. Import or paste `openapi.yaml`.
4. Ask the GPT to call `getTwseStockMetrics` when the user enters a Taiwan stock code.

Example user message:

```text
2330
```
