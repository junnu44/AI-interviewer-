# AI Interview System (Gemini) - Full Scaffold

## Overview
This scaffold provides a local Flask app that demonstrates:
- Candidate flow: details + resume upload, voice-driven interview, camera preview
- AI-generated adaptive questions (4 categories x 5 = 20)
- Gemini-based evaluation (with fallback)
- Admin dashboard to view candidates and responses

## Quickstart
1. Create venv and activate.
2. pip install -r requirements.txt
3. Copy .env.example to .env and set GEMINI_API_KEY
4. python app.py
5. Open http://127.0.0.1:5000
