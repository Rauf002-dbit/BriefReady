from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="BriefReady API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)

@app.get("/")
def health():
    return {"status": "ok"}

@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    # Fixed sample data for now; the LLM replaces this later
    return {
        "sample": True,
        "original": req.text,
        "findings": [
            {"item": "E-commerce website", "status": "Confirmed", "evidence": "e-commerce website"},
            {"item": "Design style", "status": "Unclear", "evidence": "modern"},
            {"item": "Number of pages", "status": "Missing", "evidence": None},
        ],
        "questions": [
            "Which pages do you need?",
            "Do you have example sites you like?",
        ],
    }