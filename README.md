# BudgetTrip — A Budget-Friendly Travel Planning and Cost Estimation System

**Academic Project (B.Tech Final Year)**  
Department of Computer Science and Engineering (AI & ML)  
Sri Venkateswara College of Engineering, Tirupati — Team 5  
Guide: Dr. A. Revathi

---

## 1. Project Overview

**BudgetTrip** is a database-driven, rule-based travel planning and cost estimation web application built strictly without AI or machine learning. Given a user's **source city, destination city, number of travellers, trip duration (days), and total budget (INR)**, the system queries structured MySQL reference data, presents **three curated default options** per category (hotels, restaurants, tourist attractions) along with train/bus/car transport choices, computes complete itemized expenses on the Python/Flask backend, checks budget affordability, recommends cheaper stored alternatives when over budget, recalculates instantaneously after any change, and visualizes routes and selected places on Google Maps.

> **Reference Pricing Note:** All transport fares, hotel tariffs, restaurant meal rates, local commute rates, and attraction entry fees stored in `database/budgettrip.sql` are **estimated/reference prices** for deterministic budget planning and academic demonstration—not live booking quotes or real-time operator availability.

---

## 2. Technology Stack

- **Frontend:** HTML5, CSS3, JavaScript (ES6), Bootstrap 5, DM Sans & Playfair Display typography
- **Backend:** Python 3.10+, Flask 3.x (Blueprints, modular services)
- **Database:** MySQL 8.0 (`mysql-connector-python`)
- **Maps:** Google Maps Platform (Maps JavaScript API + optional Distance Matrix API, with structured route/marker fallback when unconfigured)
- **Supporting Libraries:** `pandas` (Admin CSV export), `requests` (Google Maps REST calls), `python-dotenv`, `Werkzeug` (PBKDF2-SHA256 password hashing), `pytest`

---

## 3. Project Architecture

```text
BudgetTrip/
├── app.py                     # Flask app factory, error handlers, template filters
├── config.py                  # Environment-driven configuration
├── db.py                      # MySQL connection pool & parameterized query helpers
├── requirements.txt           # Pinned Python dependencies
├── .env.example               # Environment variable template
├── README.md                  # Setup, Google Maps, and testing instructions
├── database/
│   └── budgettrip.sql         # Normalized 10-table schema + realistic Indian seed data
├── routes/
│   ├── main.py                # Planner, Results Dashboard, View-All pages, /api/recalculate
│   ├── auth.py                # Registration, Login, Logout, My Saved Trips
│   ├── admin.py               # Protected Admin CRUD & Pandas CSV Export
│   └── data_repo.py           # MySQL query repository
├── services/
│   ├── cost_engine.py         # Deterministic rule-based cost formulas & itinerary builder
│   ├── validator.py           # Input validation rules
│   ├── maps_service.py        # Google Maps payload builder & optional Distance Matrix helper
│   └── csv_importer.py        # Pandas CSV export utility
├── static/
│   ├── css/style.css          # Editorial travel design system
│   ├── js/app.js              # Form validation & live AJAX recalculation
│   ├── js/map.js              # Google Maps JS API + graceful fallback renderer
│   └── images/                # Local editorial travel photography
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── results.html
│   ├── hotels.html
│   ├── restaurants.html
│   ├── places.html
│   ├── trip_plan.html
│   ├── error.html
│   ├── auth/
│   │   ├── login.html
│   │   ├── register.html
│   │   └── my_trips.html
│   └── admin/
│       └── dashboard.html
└── tests/
    └── test_budgettrip.py     # Unit & integration tests matching IEEE test cases
```

---

## 4. Cost Calculation Model (Deterministic Python Engine)

| Component | Rule / Formula |
|---|---|
| **Train / Bus** | `price_per_person × number_of_people` |
| **Car** | `price_per_vehicle` (stored vehicle rate) |
| **Rooms Required** | `ceil(number_of_people ÷ persons_per_room)` |
| **Nights** | `max(1, number_of_days - 1)` |
| **Hotel Cost** | `price_per_night × rooms × nights` |
| **Food Cost** | `price_per_person_per_day × number_of_people × number_of_days` |
| **Tourist Attractions** | `sum(entry_fee × number_of_people)` across selected places |
| **Local Transport** | `(minimum_fare + per_km_charge × 15 km/day) × number_of_days` |
| **Miscellaneous** | `₹150 × number_of_people × number_of_days` |
| **Total Trip Cost** | Sum of all 6 components above |
| **Remaining / Exceeded** | `budget - total_cost` (Affordable if `>= 0`; Over Budget if `< 0`) |

Default option selection sorts deterministically by `priority ASC, rating DESC, price ASC` and returns the first 3 records.

---

## 5. Installation & Database Setup

### Step 1: Create & Activate Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 2: Import the MySQL Schema & Sample Data

1. Ensure MySQL Server (8.0+) is running.
2. Import `database/budgettrip.sql`:
   ```bash
   mysql -u root -p < database/budgettrip.sql
   ```
   *(On Windows if `mysql` is not on PATH, use `"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p` and run `source d:/budget-plan/database/budgettrip.sql;`.)*
3. This creates the `budgettrip` database with all 10 normalized tables (`users`, `destinations`, `routes`, `transportation`, `hotels`, `restaurants`, `tourist_places`, `local_transport`, `trips`, `trip_places`) and populates 6 destinations, 17 Indian corridors, and realistic reference pricing.

### Step 3: Configure `.env`

Copy `.env.example` to `.env` and set your MySQL credentials and Flask secret key:
```bash
cp .env.example .env
```
Edit `.env`:
```ini
SECRET_KEY=replace-with-a-random-string
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_actual_mysql_password
MYSQL_DATABASE=budgettrip
GOOGLE_MAPS_API_KEY=
```

---

## 6. Google Maps Platform Setup Instructions

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create/select a project.
2. Enable **Maps JavaScript API** (required for interactive map & markers) and optionally **Directions API** and **Distance Matrix API**.
3. Create an API key under **APIs & Services → Credentials** and restrict it to HTTP referrers (`http://127.0.0.1:5000/*`, `http://localhost:5000/*`).
4. Paste the key into `GOOGLE_MAPS_API_KEY=` in `.env`.
5. **Fallback Behavior:** If `GOOGLE_MAPS_API_KEY` is blank or invalid, `static/js/map.js` automatically displays a structured Route & Location Overview card with corridor distance, GPS coordinates of every selected hotel, restaurant, and attraction, and an external Google Maps directions link—never a broken map error box.

---

## 7. Running & Deploying the Application

### Local Development
```bash
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

### Production Deployment (Debug Disabled)
Ensure `.env` has `FLASK_ENV=production` and `FLASK_DEBUG=0`, then serve with a production WSGI server:

**Windows (Waitress):**
```powershell
.\.venv\Scripts\waitress-serve --host=127.0.0.1 --port=5000 app:app
```

**Linux / macOS (Gunicorn or Waitress):**
```bash
waitress-serve --host=0.0.0.0 --port=5000 app:app
```

Health check endpoint: `GET /health` returns HTTP `200` (`{"status": "ok", "database": "connected"}`) when MySQL is reachable.

### Deploying to Vercel (Serverless Flask + Cloud MySQL)
Because Vercel functions are serverless and do not host a local MySQL daemon, you must connect BudgetTrip to a cloud-hosted MySQL 8.0 database (such as Aiven for MySQL, Railway MySQL, TiDB Cloud, or Google Cloud SQL):

1. Provision a cloud MySQL 8.0 database and import `database/budgettrip.sql`.
2. Push this repository to GitHub (`.gitignore` and `.vercelignore` automatically exclude `.env`, `.venv`, and local caches).
3. Import the GitHub repository in the **Vercel Dashboard** (`vercel.json` routes all requests directly to `app.py` with static asset support).
4. Add these **Environment Variables** in **Vercel → Project Settings → Environment Variables**:
   - `FLASK_ENV=production`
   - `FLASK_DEBUG=0`
   - `SECRET_KEY=<64-char random hex string>` (required so sessions & CSRF work consistently across serverless instances)
   - `SESSION_COOKIE_SECURE=1`
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE=budgettrip`
   - `GOOGLE_MAPS_API_KEY` (optional; add your Vercel domain under HTTP referrer restrictions if used)
5. Deploy and verify `https://<your-app>.vercel.app/health` returns `{"status": "ok", "database": "connected"}`.

### Seeded Demo Accounts (Change passwords in production)
- **Traveller Account:** `traveller@budgettrip.in` / `Travel@123`
- **Admin Account:** `admin@budgettrip.in` / `Admin@123`

---

## 8. Test Cases & Execution

### Implemented Test Coverage (`tests/test_budgettrip.py`)

| Test Case | Action | Expected Result |
|---|---|---|
| **Valid Input** | Hyderabad → Goa, 4 people, 3 days, ₹30,000, Train | Computes ₹19,490 total, ₹10,510 remaining, Affordable status |
| **Low Budget** | Same trip with ₹12,000 budget | Displays Over Budget by ₹7,490 and cheaper stored alternatives |
| **Hotel Change** | Switch from 2/room hotel to 4/room dorm | Rooms recalculate (`ceil(4/4)=1`), hotel & total cost update |
| **Transport Change** | Train → Bus → Car | Train/Bus multiply by 4; Car uses stored vehicle rate (₹9,800) |
| **Place Change** | Replace Basilica (₹40) with Dudhsagar (₹400) | Place cost increases by `(400 - 40) × 4 = ₹1,440` and itinerary updates |
| **Invalid Values** | `0` travellers, `-2` days, `-500` budget, same city | HTTP 400 with clear validation error messages |
| **Missing Data** | Unsupported route (`UnknownCity → Nowhere`) | HTTP 404 with informative message and no crash |
| **User Accounts & Admin** | Register/login, save trip, non-admin hits `/admin/` | Saved trip owned by user; `/admin/` returns 403 for non-admins |

### Run Automated Tests

```bash
pytest -v
```
