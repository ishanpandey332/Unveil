# 🔍 Unveil — AI Content Detection Platform

Unveil is an AI content detection tool built to figure out if text, images, videos, or URLs are synthetic or human-generated. It uses various AI models (like LLaMA 3.3 and LLaMA 4 Scout) under the hood to analyze content and give you a confidence score.

---

## 🚀 Live Demo

**Web App**: [https://unveil-drab-chi.vercel.app](https://unveil-drab-chi.vercel.app)  
**Developer Docs**: `/docs` (API access)  
**Benchmarks**: `/benchmarks`

---

## 🖼️ Preview

| Landing Page | Dashboard | Detect Page |
| :---: | :---: | :---: |
| ![Landing Page](assets/landing.png) | ![Dashboard](assets/dashboard.png) | ![Detect Page](assets/detect.png) |

---

## ✨ What it does

- 📝 **Text Analysis**: Checks text for AI-generated patterns and burstiness using LLaMA 3.3 70B, with phrase-by-phrase highlighting.
- 🖼️ **Image Scanner**: Spots synthetic artifacts from generators like Midjourney or DALL-E.
- 🎬 **Video Deepfake Checker**: Breaks down videos frame-by-frame and scores them with LLaMA 4 Scout.
- 📰 **Fake News Checker**: Cross-references claims against verified sources using the Google Fact Check API.
- 🧩 **Chrome Extension**: Lets you right-click and scan web content directly from your browser.

---

## 🛠️ Tech Stack

- **Frontend**: React, Vite, Tailwind CSS, Recharts (for charts), jsPDF
- **Backend**: Python, FastAPI, SQLAlchemy, Alembic
- **Database**: PostgreSQL
- **Auth & Payments**: JWT, Stripe / Razorpay
- **AI Models**: LLaMA-3.3-70B, LLaMA-4-Scout-17B, Sightengine, ZeroGPT API

---

## ⚙️ Running Locally

### Prerequisites
- Python 3.10+
- Node.js v18+
- `ffmpeg` installed and added to your `PATH` (needed for video processing)
- PostgreSQL database

### 1. Clone the repo
```bash
git clone https://github.com/ishanpandey332/Unveil.git
cd Unveil
```

### 2. Backend Setup (FastAPI)
```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the `backend` folder:
```env
PORT=8000
DATABASE_URL="postgresql://user:password@localhost:5432/unveil"
GROQ_API_KEY=your_key
SIGHTENGINE_USER=your_user
SIGHTENGINE_SECRET=your_secret
GOOGLE_FACT_CHECK_KEY=your_key
JWT_SECRET=your_secret
```

Set up the database and run the server:
```bash
alembic upgrade head
python run.py
```
*The API will be running on `http://localhost:8000`.*

### 3. Frontend Setup (React)
```bash
cd ../client
npm install
npm run dev
```
*Open `http://localhost:5173` to see the app.*

---

## 🧩 API Usage Example

You can hit the API directly if you pass your `x-api-key`.

**Request**:
```bash
curl -X POST "http://localhost:8000/api/v1/detect/text" \
  -H "Content-Type: application/json" \
  -H "x-api-key: uv_live_your_key_here" \
  -d '{"text": "Your textual snippet to analyze..."}'
```

**Response**:
```json
{
  "success": true,
  "verdict": "ai",
  "confidence": 98.4,
  "scores": {
    "ai": 98,
    "human": 2
  }
}
```

---

## 👥 Built By
**Ishan Pandey**
*GitHub*: [ishanpandey332](https://github.com/ishanpandey332)

## 📄 License
MIT License
