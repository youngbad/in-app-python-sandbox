import os
import json
import sqlite3
import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from engine import execute_code

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DRAFTS_DIR = "drafts"
os.makedirs(DRAFTS_DIR, exist_ok=True)
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

def get_db():
    conn = sqlite3.connect(os.path.join(DATA_DIR, "metadata.db"))
    conn.row_factory = sqlite3.Row
    return conn

# Init DB
with get_db() as conn:
    conn.execute('''CREATE TABLE IF NOT EXISTS drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT,
        created_at TEXT
    )''')

class RunRequest(BaseModel):
    code: str
    input_data: str

class DraftRequest(BaseModel):
    code: str

@app.post("/run")
def run_code(req: RunRequest):
    try:
        json_input = json.loads(req.input_data)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON input")
        
    result = execute_code(req.code, json_input)
    return result

@app.post("/save-draft")
def save_draft(req: DraftRequest):
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(id) FROM drafts")
        count = cursor.fetchone()[0]
        version = f"version_{count + 1:03d}"
        filename = f"{version}_{timestamp}.py"
        filepath = os.path.join(DRAFTS_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(req.code)

        cursor.execute("INSERT INTO drafts (filename, created_at) VALUES (?, ?)", (filename, timestamp))
        conn.commit()

    return {"status": "ok", "filename": filename, "version": version}

@app.get("/drafts")
def get_drafts():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM drafts ORDER BY id DESC")
        rows = cursor.fetchall()
        return [dict(r) for r in rows]

@app.get("/draft/{filename}")
def get_draft(filename: str):
    filepath = os.path.join(DRAFTS_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Draft not found")
    with open(filepath, "r", encoding="utf-8") as f:
        return {"code": f.read()}
