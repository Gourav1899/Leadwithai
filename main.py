from fastapi import FastAPI, HTTPException, Depends, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List
import sqlite3
import csv
import io
import os
import json
from datetime import datetime
import uvicorn

# ─── App Setup ───────────────────────────────────────────────────────────────
app = FastAPI(title="LeadGen CRM API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # apni Lovable site ka URL yahan daal sakte ho
    allow_methods=["*"],
    allow_headers=["*"],
)

API_SECRET_KEY = os.getenv("API_SECRET_KEY", "changeme-secret-key")
DB_PATH = os.getenv("DB_PATH", "leads.db")

# ─── Database Setup ──────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id TEXT PRIMARY KEY,
            name TEXT,
            category TEXT,
            address TEXT,
            phone TEXT,
            website TEXT,
            google_maps_url TEXT,
            rating REAL DEFAULT 0,
            total_reviews INTEGER DEFAULT 0,
            business_status TEXT DEFAULT 'OPERATIONAL',
            description TEXT,
            is_open_now INTEGER,
            lat REAL DEFAULT 0,
            lng REAL DEFAULT 0,
            has_website INTEGER DEFAULT 0,
            has_phone INTEGER DEFAULT 0,
            lead_score INTEGER DEFAULT 0,
            top_review_author TEXT,
            top_review_rating REAL DEFAULT 0,
            top_review_text TEXT,
            call_status INTEGER DEFAULT 0,
            msg_status INTEGER DEFAULT 0,
            response_note TEXT,
            scraped_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ─── Pydantic Models ─────────────────────────────────────────────────────────
class TopReview(BaseModel):
    author: Optional[str] = ""
    rating: Optional[float] = 0
    text: Optional[str] = ""
    time: Optional[str] = ""

class LeadIn(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = ""
    category: Optional[str] = ""
    address: Optional[str] = ""
    phone: Optional[str] = ""
    website: Optional[str] = ""
    googleMapsUrl: Optional[str] = ""
    rating: Optional[float] = 0
    totalReviews: Optional[int] = 0
    businessStatus: Optional[str] = "OPERATIONAL"
    description: Optional[str] = ""
    isOpenNow: Optional[bool] = None
    lat: Optional[float] = 0
    lng: Optional[float] = 0
    hasWebsite: Optional[bool] = False
    hasPhone: Optional[bool] = False
    leadScore: Optional[int] = 0
    topReview: Optional[TopReview] = None
    scrapedAt: Optional[str] = None

class LeadUpdate(BaseModel):
    call_status: Optional[int] = None
    msg_status: Optional[int] = None
    response_note: Optional[str] = None

# ─── Auth Helper ─────────────────────────────────────────────────────────────
def verify_api_key(x_api_key: str = Header(default="")):
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return x_api_key

# ─── Health Check ────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {"status": "ok", "message": "LeadGen CRM API is running 🚀"}

@app.get("/health")
def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

# ─── WEBHOOK: Receive leads from n8n ─────────────────────────────────────────
@app.post("/api/leads", status_code=201)
def receive_lead(lead: LeadIn, x_api_key: str = Header(default="")):
    """
    n8n is lead data ko yahan POST karega.
    x-api-key header me API_SECRET_KEY hona chahiye.
    """
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

    if not lead.id:
        import uuid
        lead.id = str(uuid.uuid4())

    review = lead.topReview
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Upsert — agar same ID aa jaye toh update karo
    c.execute("""
        INSERT INTO leads (
            id, name, category, address, phone, website,
            google_maps_url, rating, total_reviews, business_status,
            description, is_open_now, lat, lng, has_website, has_phone,
            lead_score, top_review_author, top_review_rating, top_review_text,
            scraped_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            phone=excluded.phone,
            website=excluded.website,
            rating=excluded.rating,
            total_reviews=excluded.total_reviews,
            lead_score=excluded.lead_score,
            scraped_at=excluded.scraped_at
    """, (
        lead.id, lead.name, lead.category, lead.address, lead.phone,
        lead.website, lead.googleMapsUrl, lead.rating, lead.totalReviews,
        lead.businessStatus, lead.description,
        1 if lead.isOpenNow else 0,
        lead.lat, lead.lng,
        1 if lead.hasWebsite else 0,
        1 if lead.hasPhone else 0,
        lead.leadScore,
        review.author if review else "",
        review.rating if review else 0,
        review.text if review else "",
        lead.scrapedAt or datetime.utcnow().isoformat()
    ))
    conn.commit()
    conn.close()

    return {"success": True, "id": lead.id, "name": lead.name}

# ─── GET: Fetch all leads (for frontend) ─────────────────────────────────────
@app.get("/api/leads")
def get_leads(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    has_phone: Optional[bool] = Query(None),
    has_website: Optional[bool] = Query(None),
    min_score: Optional[int] = Query(None),
    call_status: Optional[int] = Query(None),
    limit: int = Query(100, le=500),
    offset: int = Query(0),
    db: sqlite3.Connection = Depends(get_db)
):
    """Frontend ke liye leads fetch karo — filters ke saath."""
    query = "SELECT * FROM leads WHERE 1=1"
    params = []

    if search:
        query += " AND (name LIKE ? OR phone LIKE ? OR address LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like, like])
    if category:
        query += " AND category LIKE ?"
        params.append(f"%{category}%")
    if has_phone is not None:
        query += " AND has_phone = ?"
        params.append(1 if has_phone else 0)
    if has_website is not None:
        query += " AND has_website = ?"
        params.append(1 if has_website else 0)
    if min_score is not None:
        query += " AND lead_score >= ?"
        params.append(min_score)
    if call_status is not None:
        query += " AND call_status = ?"
        params.append(call_status)

    # Count total
    count_row = db.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()
    total = count_row[0]

    query += " ORDER BY lead_score DESC, rating DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    rows = db.execute(query, params).fetchall()
    leads = [dict(r) for r in rows]

    # Stats
    stats = db.execute("""
        SELECT 
            COUNT(*) as total,
            SUM(call_status) as called,
            SUM(msg_status) as messaged,
            ROUND(AVG(rating), 1) as avg_rating,
            SUM(has_phone) as with_phone,
            SUM(has_website) as with_website
        FROM leads
    """).fetchone()

    return {
        "leads": leads,
        "total": total,
        "stats": dict(stats) if stats else {}
    }

# ─── GET single lead ─────────────────────────────────────────────────────────
@app.get("/api/leads/{lead_id}")
def get_lead(lead_id: str, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    return dict(row)

# ─── PATCH: Update call/msg status ───────────────────────────────────────────
@app.patch("/api/leads/{lead_id}")
def update_lead(lead_id: str, update: LeadUpdate, db: sqlite3.Connection = Depends(get_db)):
    """Frontend se call/msg status aur notes update karo."""
    fields = []
    values = []
    if update.call_status is not None:
        fields.append("call_status = ?")
        values.append(update.call_status)
    if update.msg_status is not None:
        fields.append("msg_status = ?")
        values.append(update.msg_status)
    if update.response_note is not None:
        fields.append("response_note = ?")
        values.append(update.response_note)

    if not fields:
        raise HTTPException(status_code=400, detail="No fields to update")

    values.append(lead_id)
    db.execute(f"UPDATE leads SET {', '.join(fields)} WHERE id = ?", values)
    db.commit()
    return {"success": True}

# ─── DELETE single lead ───────────────────────────────────────────────────────
@app.delete("/api/leads/{lead_id}")
def delete_lead(lead_id: str, x_api_key: str = Header(default=""), db: sqlite3.Connection = Depends(get_db)):
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    db.execute("DELETE FROM leads WHERE id = ?", (lead_id,))
    db.commit()
    return {"success": True}

# ─── DELETE all leads ─────────────────────────────────────────────────────────
@app.delete("/api/leads")
def delete_all_leads(x_api_key: str = Header(default=""), db: sqlite3.Connection = Depends(get_db)):
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    db.execute("DELETE FROM leads")
    db.commit()
    return {"success": True, "message": "All leads deleted"}

# ─── EXPORT CSV ──────────────────────────────────────────────────────────────
@app.get("/api/export/csv")
def export_csv(db: sqlite3.Connection = Depends(get_db)):
    """Saare leads CSV me download karo."""
    rows = db.execute("SELECT * FROM leads ORDER BY lead_score DESC").fetchall()

    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row))

    output.seek(0)
    filename = f"leads_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ─── STATS endpoint ───────────────────────────────────────────────────────────
@app.get("/api/stats")
def get_stats(db: sqlite3.Connection = Depends(get_db)):
    stats = db.execute("""
        SELECT 
            COUNT(*) as total_leads,
            SUM(call_status) as total_called,
            SUM(msg_status) as total_messaged,
            ROUND(AVG(rating), 2) as avg_rating,
            SUM(has_phone) as leads_with_phone,
            SUM(has_website) as leads_with_website,
            ROUND(AVG(lead_score), 1) as avg_lead_score,
            MAX(scraped_at) as last_scraped
        FROM leads
    """).fetchone()
    
    category_breakdown = db.execute("""
        SELECT category, COUNT(*) as count 
        FROM leads 
        GROUP BY category 
        ORDER BY count DESC 
        LIMIT 10
    """).fetchall()

    return {
        "summary": dict(stats),
        "by_category": [dict(r) for r in category_breakdown]
    }

# ─── Run ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
