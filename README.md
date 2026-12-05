# Mama Murliwala — Smart Biometric Attendance & Automated Payroll System

A 100% offline-capable, locally hosted **Biometric Attendance & Payroll Management System** built for **Mama Murliwala**, featuring USB biometric log imports (`.txt`, `.dat`, `.csv`, `.xlsx`, `.xls`), automated attendance calculations, Wednesday Weekly Off + Sandwich Rule, ₹10/10-min Overtime & Shortfall slabs, dated Salary Advances, and PDF/Excel/CSV reporting.

---

## 1. Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 14 (App Router), React 18, TypeScript | Admin UI, Staff Calendar, Payroll, Reports |
| **Styling & Motion** | Tailwind CSS, Framer Motion, Lucide Icons, Recharts | Light/Dark Theme, Collapsible Sidebar, Charts |
| **Backend** | Python 3.11+, FastAPI, Uvicorn | REST APIs, Attendance & Payroll Engines |
| **Data & Exports** | Pandas, OpenPyXL, ReportLab | Biometric File Parser, Excel/CSV & PDF Salary Slips |
| **Database** | SQLite (Default, local file) / PostgreSQL 16 (Optional) | Relational storage (`attendance.db` or `DATABASE_URL`) |
| **Security** | JWT (`python-jose`) + `bcrypt` | Admin ID/Password authentication & role checks |

---

## 2. Project Structure

```text
attendance/
├── backend/
│   ├── app/
│   │   ├── core/          # Config (DATA_DIR, DB URL, Secret Key), Security, DB session
│   │   ├── models/        # SQLAlchemy relational models (14 tables)
│   │   ├── routers/       # Auth, Employees, Biometric, Attendance, Payroll, Dashboard, Reports, Audit
│   │   ├── services/      # Attendance Engine, Payroll Engine, Biometric Importer, Exports, Audit
│   │   ├── main.py        # FastAPI entrypoint
│   │   └── seed.py        # Initial Admin, PayrollRule, WeeklyOff, Device seeder
│   ├── tests/             # Pytest unit & integration tests
│   └── requirements.txt
├── frontend/
│   ├── src/app/           # Next.js App Router pages (Dashboard, Employees, Biometric, Attendance, Payroll, Reports, Settings, Login)
│   ├── src/components/    # AppShell (Collapsible Sidebar, Theme Toggle), MotionPrimitives
│   └── src/lib/           # API client, Auth context, Theme provider, Period & Time helpers
├── windows/
│   ├── 1_Install_Setup.bat    # One-time Windows setup & Desktop shortcut creator
│   ├── MamaMurliwala.vbs      # Silent Desktop software launcher (Chrome/Edge App Mode)
│   ├── Start_Servers.bat      # Background Backend & Frontend starter
│   └── Stop_MamaMurliwala.bat # Stop background servers
├── MAMA_MURLIWALA_PAYROLL_LOGIC.txt
├── WINDOWS_SETUP_GUIDE.txt
├── docker-compose.yml
├── start.sh
└── MamaMurliwala.command
```

---

## 3. Core Attendance & Payroll Rules

Full mathematical specification is documented in [`MAMA_MURLIWALA_PAYROLL_LOGIC.txt`](./MAMA_MURLIWALA_PAYROLL_LOGIC.txt). Key highlights:
- **First-In, Last-Out:** Multiple punches in a day are paired using earliest punch (IN) and latest punch (OUT) without double-counting breaks.
- **Biometric Machine Formats:** Supports `001_GLog.txt` (including `EnNo` leading zeros, double tabs `\t+`, `12-Hour` smart AM/PM inference, and duplicate punch skipping via `ON CONFLICT DO NOTHING`).
- **Fixed 30-Day Divisor:** `Per-Day Salary = Monthly Basic Salary / 30` regardless of 28/30/31-day months, with pro-rata Earned Salary for partial months.
- **Late, Shortfall & Overtime:**
  - Morning late is covered if the staff stays late in the evening to complete full daily duty.
  - Overtime starts after full duty + **Overtime Grace Period** (default `15 mins`).
  - Monthly net minutes (`Total OT mins - Total Shortfall mins`) are settled at **₹10 per 10 minutes**.
- **Wednesday Sandwich Rule (`BOTH_ADJACENT`):** Wednesday is Paid (`WEEKLY_OFF`), and is only marked `SANDWICH_ABSENT` (Unpaid) if **both** Tuesday and Thursday are original `ABSENT`.
- **Staff Controls:** Per-staff **Approved Chutti** (`FULL_TIME` / `HALF_TIME`), **Free Paid Leaves / Month**, and **Exempt from OT/Shortfall** toggle.
- **Salary Advances:** Dated advances/bonuses ledger; negative net salary (`- ₹...`) automatically carries forward to the next month.

---

## 4. Changing Default Admin Username & Password

Default credentials are created in `backend/app/seed.py` (lines 14–23):
- **Default Username:** `admin`
- **Default Password:** `admin123`

Before deploying to your shop PC:
1. Open `backend/app/seed.py` and change `"admin"` and `"admin123"` to your preferred credentials.
2. If you are starting with a **fresh database** on the shop PC, those new credentials will be created automatically on first launch.
3. If you are updating an **existing** `attendance.db`, run:
   ```bash
   cd backend
   .venv/bin/python -c "from app.core.database import SessionLocal; from app.models.models import AdminUser; from app.core.security import hash_password; db=SessionLocal(); u=db.query(AdminUser).first(); u.username='NEW_USER'; u.hashed_password=hash_password('NEW_PASS'); db.commit()"
   ```

---

## 5. Running Locally on macOS

### Option A: One-Click Production Launcher
```bash
chmod +x start.sh MamaMurliwala.command
./start.sh
```
Or double-click `MamaMurliwala.command` in Finder (you can create a Desktop Alias for 1-click access).

### Option B: Manual Development Mode
**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

---

## 6. Transferring to Shop Windows PC (Via GitHub Private Repo)

### Step A: Push from Mac to a Private GitHub Repository
`.gitignore` is pre-configured to exclude `.venv`, `node_modules`, `.next`, `.secret_key`, and `attendance.db`.
```bash
git init
git add .
git commit -m "Mama Murliwala Attendance & Payroll System"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_PRIVATE_REPO.git
git push -u origin main
```

### Step B: Download & One-Time Setup on Shop Windows PC
1. On the Windows PC, install **Python 3.11+** (check **"Add Python to PATH"**) and **Node.js 18+ LTS**.
2. Open your Private GitHub Repository → click **Code → Download ZIP**.
3. Extract the ZIP so the folder path is `C:\MamaMurliwala` (with `backend`, `frontend`, `windows` directly inside `C:\MamaMurliwala`).
4. Double-click **`C:\MamaMurliwala\windows\1_Install_Setup.bat`**.
   - Creates `C:\MamaMurliwala_Data` (all database files are saved locally here).
   - Installs Python & Node.js dependencies and builds the production frontend.
   - Creates a **"Mama Murliwala"** shortcut on the Desktop.

### Step C: Daily Use & Backup (100% Offline)
- **Open App:** Double-click **"Mama Murliwala"** on the Desktop (opens in Chrome/Edge App Mode like native desktop software, with no terminal window).
- **Stop Servers (if needed):** Run `C:\MamaMurliwala\windows\Stop_MamaMurliwala.bat`.
- **Backup Data:** Weekly, copy **`C:\MamaMurliwala_Data\attendance.db`** to a USB drive or backup folder.

---

## 7. Verification & Tests

Run backend unit & API tests:
```bash
cd backend
.venv/bin/python -m pytest -v
```

Run frontend production build check:
```bash
cd frontend
npm run build
```
