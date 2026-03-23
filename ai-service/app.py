"""
AI LearnMate – FastAPI AI Service (Final Clean Version)
"""

import os
import warnings
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq
from google import genai
import httpx

warnings.filterwarnings("ignore")
load_dotenv()

# ===========================================================
# API CLIENTS
# ===========================================================

groq_client = Groq(
    api_key=os.getenv("GROQ_API_KEY"),
    http_client=httpx.Client(timeout=60.0)
)

gemini_client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

# ===========================================================
# FASTAPI APP
# ===========================================================

app = FastAPI(title="AI LearnMate Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===========================================================
# 🎤 TRANSCRIBE
# ===========================================================

@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    try:
        audio_bytes = await file.read()

        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty file")

        response = groq_client.audio.transcriptions.create(
            file=(file.filename, audio_bytes),
            model="whisper-large-v3"
        )

        return {
            "success": True,
            "transcript": response.text
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===========================================================
# 📝 SUMMARIZE
# ===========================================================

@app.post("/summarize-raw")
async def summarize_raw(
    text: str = Body(..., media_type="text/plain"),
    summary_type: str = "medium"
):
    try:
        prompt = f"""
You are an educational assistant.

Summarize the lecture in {summary_type} format.
Return only clean text.

Lecture:
{text}
"""

        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        if not response.text:
            raise HTTPException(status_code=500, detail="Empty response")

        return {
            "success": True,
            "summary": response.text.strip()
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===========================================================
# ❓ QUIZ
# ===========================================================

class QuizRequest(BaseModel):
    text: str


@app.post("/generate-quiz")
async def generate_quiz(request: QuizRequest):
    try:
        prompt = f"""
You are an educational assistant.

Generate 6 short and clear revision questions.

Rules:
- Each question must be simple and concise.
- Maximum 15 words per question.
- Avoid complex wording.
- Focus on key concepts only.
- Return ONLY numbered list.
- No explanation.

Lecture:
{request.text}
"""

        response = gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        if not response.text:
            raise HTTPException(status_code=500, detail="Empty response")

        questions = response.text.strip().split("\n")

        return {
            "success": True,
            "questions": questions
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===========================================================
# HEALTH
# ===========================================================

@app.get("/health")
def health():
    return {"status": "ok"}