"""
AI LearnMate – Correct & Stable FastAPI Backend
"""

import os
import re
import tempfile
import warnings
from fastapi import Body
from typing import List, Optional
from transformers import pipeline
from pydantic import BaseModel


from difflib import SequenceMatcher
import random # Add this at the top of your file if not there

from fastapi import FastAPI, UploadFile, File, HTTPException, Body, Query
from fastapi.middleware.cors import CORSMiddleware

from faster_whisper import WhisperModel
from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM

warnings.filterwarnings("ignore")

# -------------------------
# Windows ffmpeg path
# -------------------------
os.environ["PATH"] += os.pathsep + r"C:\ffmpeg-8.0.1-essentials_build\bin"

# -------------------------
# FastAPI App
# -------------------------
app = FastAPI(title="AI LearnMate Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------
# GLOBAL MODELS
# -------------------------
WHISPER_MODEL: Optional[WhisperModel] = None
SUMMARIZER = None
QG_TOKENIZER = None
QG_MODEL = None

# -------------------------
# MODEL LOADING
# -------------------------
@app.on_event("startup")
def load_models():
    global WHISPER_MODEL, SUMMARIZER, QG_TOKENIZER, QG_MODEL

    print("\n========== LOADING MODELS ==========\n")

    WHISPER_MODEL = WhisperModel("small", device="cpu", compute_type="int8")

    SUMMARIZER = pipeline(
        "summarization",
        model="sshleifer/distilbart-cnn-12-6"
    )

    QG_TOKENIZER = AutoTokenizer.from_pretrained(
        "iarfmoose/t5-base-question-generator"
    )
    QG_MODEL = AutoModelForSeq2SeqLM.from_pretrained(
        "iarfmoose/t5-base-question-generator"
    )

    print("\n========== MODELS READY ==========\n")

# -------------------------
# HELPERS
# -------------------------
def clean_transcript(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    return re.sub(r"[^a-zA-Z0-9\s\.,:;'\-\?\!\(\)]", "", text)

def clean_question(q: str) -> str:
    q = re.sub(r"<\/?hl>", "", q)
    q = re.sub(r"\s+", " ", q).strip()
    
    # Fix: Remove ANY trailing question marks first, then add exactly one
    q = q.rstrip("?")
    q += "?"
    
    # Capitalize the first letter just in case
    q = q[0].upper() + q[1:]
    return q

def is_similar(a: str, b: str) -> bool:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio() > 0.75

# -------------------------
# /transcribe
# -------------------------
@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    if not WHISPER_MODEL:
        raise HTTPException(503, "Speech model not loaded")

    suffix = os.path.splitext(file.filename)[1] or ".mp3"

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        path = tmp.name

    try:
        segments, _ = WHISPER_MODEL.transcribe(path)
        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
        return {"success": True, "transcript": clean_transcript(text)}
    finally:
        try:
            os.remove(path)
        except:
            pass

# -------------------------
# /summarize-raw
# -------------------------

@app.post("/summarize-raw")
async def summarize_raw(
    text: str = Body(..., media_type="text/plain"),
    summary_type: str = "medium"
):
    if summary_type == "short":
        max_length = 60
        min_length = 30
    elif summary_type == "medium":
        max_length = 120
        min_length = 60
    elif summary_type == "detailed":
        max_length = 250
        min_length = 150
    elif summary_type == "notes":
        max_length = 400
        min_length = 200
    else:
        max_length = 120
        min_length = 60

    summary = SUMMARIZER(
        text,
        max_length=max_length,
        min_length=min_length,
        do_sample=False
    )[0]["summary_text"]

    return {
        "success": True,
        "summary_type": summary_type,
        "summary": summary
    }





def extract_key_sentences(text: str, limit=6):
    sentences = re.split(r"(?<=[.!?])\s+", text)
    scored = []

    keywords = [
        "is", "are", "defined", "refers", "used", "allows",
        "provides", "enables", "consists", "types", "models",
        "advantages", "benefits", "challenges"
    ]

    for s in sentences:
        score = sum(1 for k in keywords if k in s.lower())
        if len(s.split()) >= 10:
            scored.append((score, s))

    scored.sort(reverse=True, key=lambda x: x[0])
    return [s for _, s in scored[:limit]]





def extract_subject(sentence: str) -> str:
    sentence = re.sub(r"\(.*?\)", "", sentence).strip()

    # Prefer explicit definition pattern
    if " is " in sentence.lower():
        return sentence.split(" is ")[0].strip()

    # If sentence starts with filler words, skip them
    fillers = ("this", "these", "as", "when", "while", "which")
    words = sentence.split()

    filtered = [w for w in words if w.lower() not in fillers]

    # Take first meaningful 2–3 words
    return " ".join(filtered[:3])


def sentence_to_question(sentence: str) -> str:
    s = sentence.strip()
    s_lower = s.lower()
    subject = extract_subject(s)

    if " is " in s_lower or " refers to " in s_lower:
        return f"What is {subject}?"

    if any(w in s_lower for w in ["works", "processing", "process", "allows", "enables"]):
        return f"How does {subject} work?"

    if any(w in s_lower for w in ["used", "powers", "applications", "enables"]):
        return f"What are the applications of {subject}?"

    if any(w in s_lower for w in ["benefit", "advantage", "reshaping", "improves"]):
        return f"Why is {subject} important?"

    if any(w in s_lower for w in ["ethical", "concerns", "challenges"]):
        return f"What challenges are associated with {subject}?"

    return f"Explain {subject}."

def classify_sentence(sentence: str) -> str:
    s = sentence.lower()
    if " is " in s or " refers to " in s:
        return "definition"
    if any(w in s for w in ["works", "process", "processing", "allows", "enables"]):
        return "process"
    if any(w in s for w in ["used", "powers", "applications"]):
        return "usage"
    if any(w in s for w in ["benefits", "advantages", "impact", "important", "reshaping"]):
        return "impact"
    if any(w in s for w in ["examples", "such as", "like"]):
        return "example"
    return "explanation"


def extract_concepts(text: str, limit=6):
    # Capture meaningful noun phrases / concepts
    candidates = re.findall(
        r"\b(Artificial intelligence|Machine Learning|Deep Learning|Natural Language Processing|ethical challenges|algorithmic bias|data privacy|job displacement)\b",
        text,
        re.IGNORECASE
    )

    # Normalize + unique
    concepts = []
    for c in candidates:
        c = c.strip().title()
        if c not in concepts:
            concepts.append(c)

    return concepts[:limit]

def extract_dynamic_concepts(text: str, limit=4):
    # Remove punctuation
    clean = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())

    words = clean.split()

    stopwords = {
        "the","is","are","of","and","to","in","for","with","on","as","by",
        "this","that","it","from","at","an","be","or","which","their",
        "into","these","such","using","used","over"
    }

    # Build bigrams (2-word concepts)
    bigrams = []
    for i in range(len(words) - 1):
        w1, w2 = words[i], words[i + 1]
        if w1 not in stopwords and w2 not in stopwords:
            bigrams.append(f"{w1} {w2}")

    freq = {}
    for bg in bigrams:
        freq[bg] = freq.get(bg, 0) + 1

    # Sort by frequency
    sorted_concepts = sorted(freq.items(), key=lambda x: x[1], reverse=True)

    # Title-case and return
    return [c.title() for c, _ in sorted_concepts[:limit]]



class QuizRequest(BaseModel):
    text: str



# -------------------------
# /generate-quiz (STRICT MODE)
# -------------------------
@app.post("/generate-quiz")
async def generate_quiz(request: QuizRequest):
    text = request.text
    if not text.strip():
        raise HTTPException(400, "No text provided")

    # 1. Smarter Entity Extraction (Captures "Artificial Intelligence" as one unit)
    # We look for Capitalized phrases but ignore common starting words
    raw_entities = re.findall(r'\b[A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)*\b', text)
    
    ignore_list = {
        "The", "This", "These", "It", "They", "We", "In", "On", "For", 
        "Artificial", "Intelligence" # Ignore these if they appear alone
    }
    
    # Filter candidates
    candidates = []
    for e in raw_entities:
        e_clean = e.strip()
        # Only keep if length > 3 and not in ignore list
        if len(e_clean) > 3 and e_clean not in ignore_list:
            # Avoid duplicates
            if e_clean not in candidates:
                candidates.append(e_clean)

    # Add specific technical acronyms if missed (ML, NLP, AI)
    for acronym in ["AI", "ML", "DL", "NLP", "ANI", "AGI"]:
        if acronym in text and acronym not in candidates:
            candidates.append(acronym)

    # Limit candidates to avoid timeouts
    candidates = candidates[:8]
    print(f"Generating questions for: {candidates}")

    generated_questions = []
    valid_starts = ("what", "how", "why", "which", "when", "who", "define", "explain")

    # 2. Generate Questions
    for answer in candidates:
        input_text = f"answer: {answer} context: {text}"
        
        input_ids = QG_TOKENIZER(
            input_text, 
            return_tensors="pt", 
            max_length=512, 
            truncation=True
        ).input_ids

        outputs = QG_MODEL.generate(
            input_ids,
            max_length=64,
            num_beams=4,
            early_stopping=True
        )

        q = QG_TOKENIZER.decode(outputs[0], skip_special_tokens=True)
        q = clean_question(q)

        # --- STRICT QUALITY CHECKS ---
        
        # Check 1: Must look like a question (Start with Who/What/How... and end with ?)
        if not q.lower().startswith(valid_starts):
            continue 
            
        # Check 2: No statements posing as questions
        if " allows " in q and not q.startswith("What"): 
            continue # specific fix for "NLP allows..."

        # Check 3: Length sanity
        if len(q) < 15: 
            continue

        generated_questions.append(q)

    # 3. Deduplicate (Fuzzy Match)
    final_questions = []
    for q in generated_questions:
        is_duplicate = False
        for existing in final_questions:
            # If questions are too similar, skip
            if is_similar(q, existing) or q in existing or existing in q:
                is_duplicate = True
                break
        if not is_duplicate:
            final_questions.append(q)

    # 4. Fallback if T5 was too strict
    if len(final_questions) < 5:
        templates = [
            "Explain the concept of {}.",
            "What is the significance of {}?",
            "Write a short note on {}.",
            "How is {} defined in this context?"
        ]
        
        for c in candidates:
            if len(final_questions) >= 6: break
            
            # Pick a random template to avoid repetition
            template = random.choice(templates)
            fq = template.format(c)
            
            # Check if this question effectively already exists
            if not any(c in q for q in final_questions):
                final_questions.append(fq)

    return {
        "success": True,
        "questions": final_questions[:6]
    }

# ===========================================================


# -------------------------
# /health
# -------------------------
@app.get("/health")
def health():
    return {"status": "ok"}

# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=5001, reload=True)
