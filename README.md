# Unveil

Web app and Chrome extension for detecting AI-generated text, images, video clips, and unverified news claims.

Live demo: https://unveil-drab-chi.vercel.app

## Preview

| Landing Page | Dashboard | Detect Page |
| :---: | :---: | :---: |
| ![Landing Page](assets/landing.png) | ![Dashboard](assets/dashboard.png) | ![Detect Page](assets/detect.png) |

## ✨ Features

- **Text and URL detection**: Computes local token perplexity and sentence burstiness using `distilgpt2` (`transformers` + `torch`), then runs structured JSON analysis with `openai/gpt-oss-120b` (falling back to `openai/gpt-oss-20b`) on Groq for phrase-level highlights.
- **Image detection**: Uses `qwen/qwen3.8-27b` on Groq (with optional `gemini-3.8-flash` fallback via Google AI Studio) and optional Sightengine GenAI scoring (cached and rate-capped to 500/day).
- **Video deepfake detection**: Extracts frames with `ffmpeg` and scores them per frame with `qwen/qwen3.8-27b` (or Sightengine for direct video URLs).
- **Fake news and claim check**: Checks the Google Fact Check API first and falls back to live DuckDuckGo search (`ddgs`) and Wikipedia snippets evaluated by `openai/gpt-oss-120b`.
- **Chrome extension**: Right-click context menu to scan selected text, images, or claims directly from the browser.

## Stack

- **Frontend**: React, Vite, Tailwind CSS, Recharts, jsPDF
- **Backend**: Python, FastAPI, SQLAlchemy (async), Alembic
- **Database**: PostgreSQL
- **Auth & Billing**: JWT, Stripe / Razorpay
- **Models & Search**: `distilgpt2` (`transformers`), Groq (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`), optional Google AI Studio (`gemini-3.8-flash`), optional Sightengine, Google Fact Check API, DuckDuckGo (`ddgs`), Wikipedia REST API

## Local Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL
- `ffmpeg` on `PATH` (for uploaded video frame extraction)

### 1. Backend

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and fill in your values:

```bash
cp .env.example .env
```

Run migrations and start the API:

```bash
alembic upgrade head
python run.py
```

The API runs on `http://localhost:8000` (Swagger UI at `http://localhost:8000/docs`).

### 2. Frontend

```bash
cd client
npm install
npm run dev
```

Open `http://localhost:5173`.

## API Example

```bash
curl -X POST "http://localhost:8000/api/v1/detect/text" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_jwt_token>" \
  -d '{"text": "Your sample text to analyze (minimum 50 characters)..."}'
```

Response:

```json
{
  "success": true,
  "verdict": "ai",
  "confidence": 72,
  "scores": {
    "ai": 72,
    "human": 28
  }
}
```

## Author

Ishan Pandey ([github.com/ishanpandey332](https://github.com/ishanpandey332))

## License

MIT
