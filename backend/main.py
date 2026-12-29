from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from analyzer import analyze_request

load_dotenv()

app = FastAPI(title="BriefReady API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://brief-ready-six-topaz.vercel.app",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@app.get("/")
def health():
    return {"status": "ok", "service": "BriefReady API"}


@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    cleaned = req.text.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="Project request cannot be empty.")
    return analyze_request(cleaned)
