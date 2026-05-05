# LeadGen CRM — Python Backend

FastAPI backend for receiving GMB leads from n8n and serving them to your frontend.

---

## 📁 Files
```
leadgen-backend/
├── main.py           ← Full FastAPI app
├── requirements.txt  ← Dependencies
├── render.yaml       ← Render auto-deploy config
└── README.md
```

---

## 🚀 Render Pe Deploy Karo (Step by Step)

### Step 1 — GitHub pe upload karo
```bash
git init
git add .
git commit -m "Initial LeadGen backend"
git remote add origin https://github.com/TUMHARA_USERNAME/leadgen-backend.git
git push -u origin main
```

### Step 2 — Render pe New Web Service banao
1. https://render.com → "New" → "Web Service"
2. GitHub repo connect karo
3. Settings:
   - **Environment**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### Step 3 — Environment Variables set karo
Render Dashboard → Environment tab:
```
API_SECRET_KEY = koi_bhi_strong_password_likho
DB_PATH        = /var/data/leads.db
```

### Step 4 — Persistent Disk add karo (ZAROORI)
Render Dashboard → "Disks" tab:
- Mount Path: `/var/data`
- Size: 1 GB (free tier pe bhi milta hai)

> ⚠️ Disk ke bina SQLite data restart pe delete ho jaata hai!

### Step 5 — Deploy!
Render auto-detect karega aur deploy ho jaayega.
URL milega: `https://leadgen-crm-backend.onrender.com`

---

## 🔗 API Endpoints

| Method | Endpoint | Kya karta hai |
|--------|----------|---------------|
| GET | `/` | Health check |
| GET | `/health` | Status |
| POST | `/api/leads` | n8n se lead receive karo |
| GET | `/api/leads` | Saare leads fetch karo |
| GET | `/api/leads/{id}` | Ek lead ki detail |
| PATCH | `/api/leads/{id}` | Call/Msg status update |
| DELETE | `/api/leads/{id}` | Lead delete |
| DELETE | `/api/leads` | Saare leads delete |
| GET | `/api/export/csv` | CSV download |
| GET | `/api/stats` | Dashboard stats |

---

## 🔧 n8n Me Webhook URL kaise set karo

n8n ke "Send to Website Webhook" node me:
```
URL: https://YOUR-APP.onrender.com/api/leads
Header: x-api-key = API_SECRET_KEY (jo Render me set kiya)
```

---

## 🌐 Frontend (Lovable) se Connect karo

```javascript
// Leads fetch karo
const res = await fetch('https://YOUR-APP.onrender.com/api/leads?limit=100');
const data = await res.json();
// data.leads → array of leads
// data.stats → total, called, messaged, etc.

// Call status update karo
await fetch(`https://YOUR-APP.onrender.com/api/leads/${id}`, {
  method: 'PATCH',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ call_status: 1 })
});
```

---

## 📊 Lead Object Structure (jo n8n bhejega)

```json
{
  "id": "ChIJ...",
  "name": "Smile Care Dental Clinic",
  "category": "Dentist",
  "address": "Shop No R/5, Nagpur",
  "phone": "08007700036",
  "website": "www.drmanrajsandhu.com/",
  "googleMapsUrl": "https://maps.google.com/?cid=...",
  "rating": 4.5,
  "totalReviews": 128,
  "businessStatus": "OPERATIONAL",
  "isOpenNow": true,
  "lat": 21.1458,
  "lng": 79.0882,
  "hasWebsite": true,
  "hasPhone": true,
  "leadScore": 7,
  "topReview": {
    "author": "Rahul Sharma",
    "rating": 5,
    "text": "Best dental clinic in Nagpur...",
    "time": "2 months ago"
  },
  "scrapedAt": "2025-05-05T10:30:00Z"
}
```

---

## 🔍 Filtering Examples

```
GET /api/leads?has_phone=true              → sirf phone wale leads
GET /api/leads?has_website=false           → bina website wale (hot leads!)
GET /api/leads?min_score=5                 → high quality leads only
GET /api/leads?search=dental               → name/address search
GET /api/leads?call_status=0               → abhi tak call nahi kiye
GET /api/leads?category=dentist            → category filter
```
