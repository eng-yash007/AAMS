import calendar
import io
import re
import uuid
from datetime import date, datetime, timezone
from typing import Optional
import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.models import AttendanceRecord, BiometricDevice, BiometricRawLog, Employee, PayrollRun
from app.services.attendance_engine import recalculate_employee_range
from app.services.payroll_engine import generate_or_refresh_payroll_run


def _normalize_col(col: str) -> str:
    return str(col).strip().lower().replace("_", " ").replace("-", " ")


def detect_columns(columns: list[str]) -> dict[str, Optional[str]]:
    norm = {_normalize_col(c): c for c in columns}

    def find_match(candidates: list[str]) -> Optional[str]:
        for cand in candidates:
            for k, orig in norm.items():
                if cand in k:
                    return orig
        return None

    ts_col = find_match(["datetime", "date time", "punch time", "timestamp", "punch datetime"])
    return {
        "biometric_id": find_match(["enno", "enroll no", "enroll id", "biometric id", "user id", "emp id", "employee id", "emp code", "id"]),
        "name": find_match(["employee name", "emp name", "name"]),
        "timestamp": ts_col,
        "date": None if ts_col else find_match(["attendance date", "punch date", "date"]),
        "time": None if ts_col else find_match(["punch time", "time"]),
        "checkin": find_match(["check in", "checkin", "in time", "first in"]),
        "checkout": find_match(["check out", "checkout", "out time", "last out"]),
        "punch_type": find_match(["iomd", "punch type", "type", "in/out", "status", "mode"]),
    }


def read_biometric_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    lower = filename.lower()
    if lower.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(file_bytes), dtype=str)
    elif lower.endswith((".txt", ".dat")):
        # Collapse consecutive tabs (\t+) so misaligned GLog exports align with headers
        text = file_bytes.decode("utf-8", errors="replace")
        cleaned_lines = [re.sub(r"\t+", "\t", line.rstrip("\r\n")) for line in text.splitlines() if line.strip()]
        cleaned_bytes = "\n".join(cleaned_lines).encode("utf-8")

        df = pd.read_csv(io.BytesIO(cleaned_bytes), sep=None, engine="python", dtype=str)
        if len(df.columns) == 1:
            df = pd.read_csv(io.BytesIO(cleaned_bytes), sep=r"\s+", engine="python", dtype=str)
        # Handle headerless biometric .txt exports (e.g. first column header is numeric ID)
        first_col = str(df.columns[0]).strip()
        if first_col.isdigit():
            df = pd.read_csv(io.BytesIO(cleaned_bytes), sep=None, engine="python", header=None, dtype=str)
            if len(df.columns) == 1:
                df = pd.read_csv(io.BytesIO(cleaned_bytes), sep=r"\s+", engine="python", header=None, dtype=str)
            default_names = ["Biometric ID", "Punch Time", "Col 3", "Punch Type", "Col 5", "Col 6"]
            df.columns = [
                default_names[i] if i < len(default_names) else f"Col {i + 1}"
                for i in range(len(df.columns))
            ]
    elif lower.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(file_bytes), dtype=str)
    else:
        raise ValueError("Unsupported file format. Please upload a .csv, .txt, .dat, .xlsx, or .xls file.")
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    return df


def preview_biometric_file(file_bytes: bytes, filename: str) -> dict:
    df = read_biometric_dataframe(file_bytes, filename)
    columns = [str(c) for c in df.columns]
    suggested_mapping = detect_columns(columns)
    preview_rows = df.head(10).fillna("").astype(str).to_dict(orient="records")
    return {
        "filename": filename,
        "total_rows": len(df),
        "columns": columns,
        "suggested_mapping": suggested_mapping,
        "preview_rows": preview_rows,
    }


def _parse_dt(val: str) -> Optional[datetime]:
    if val is None or str(val).strip() == "" or str(val).lower() == "nan":
        return None
    s = re.sub(r"\s+", " ", str(val).strip())
    is_year_first = bool(re.match(r"^\d{4}[-/]", s))
    dt = pd.to_datetime(s, yearfirst=is_year_first, dayfirst=not is_year_first, errors="coerce")
    if pd.isna(dt):
        return None
    return dt.to_pydatetime().replace(tzinfo=None)


def _norm_bio_id(raw_id: str) -> str:
    s = str(raw_id).strip()
    if s.endswith(".0"):
        s = s[:-2]
    stripped = s.lstrip("0")
    return stripped if stripped else "0"


def _apply_12hr_shift_inference(dt: datetime, raw_str: str, emp: Employee) -> datetime:
    if re.search(r"\b(am|pm)\b", str(raw_str), re.IGNORECASE):
        return dt
    if 1 <= dt.hour <= 11:
        exp_in_h = int(emp.expected_checkin.split(":")[0])
        cutoff_h = max(8, exp_in_h - 1)
        if dt.hour < cutoff_h:
            return dt.replace(hour=dt.hour + 12)
    return dt


def import_biometric_file(
    db: Session,
    file_bytes: bytes,
    filename: str,
    mapping: Optional[dict[str, Optional[str]]] = None,
    device_id: Optional[int] = None,
    auto_create_missing: bool = False,
    clock_mode: str = "AUTO",
) -> dict:
    df = read_biometric_dataframe(file_bytes, filename)
    columns = [str(c) for c in df.columns]
    detected = detect_columns(columns)
    if mapping:
        for k, v in mapping.items():
            if v:
                detected[k] = v

    bio_col = detected.get("biometric_id")
    if not bio_col or bio_col not in df.columns:
        raise ValueError("Could not identify the Machine/Enroll ID column. Please map it manually.")

    # Build lookup maps for employees by exact biometric_id, stripped-zero ID, employee_code, and name
    employees = db.query(Employee).all()
    by_bio: dict[str, Employee] = {}
    by_bio_stripped: dict[str, Employee] = {}
    by_code: dict[str, Employee] = {}
    by_name: dict[str, Employee] = {}
    for e in employees:
        by_bio[str(e.biometric_id).strip().lower()] = e
        by_bio_stripped[_norm_bio_id(e.biometric_id)] = e
        if e.employee_code:
            by_code[str(e.employee_code).strip().lower()] = e
        by_name[str(e.name).strip().lower()] = e

    batch_id = str(uuid.uuid4())[:12]
    inserted = 0
    duplicates_skipped = 0
    invalid_rows = 0
    unmapped_ids: set[str] = set()
    affected_ranges: dict[int, tuple[date, date]] = {}
    seen_in_file: set[tuple[int, datetime]] = set()
    dialect_name = db.bind.dialect.name if db.bind else "sqlite"

    ts_col = detected.get("timestamp")
    date_col = detected.get("date")
    time_col = detected.get("time")
    in_col = detected.get("checkin")
    out_col = detected.get("checkout")
    type_col = detected.get("punch_type")

    name_col = detected.get("name")
    auto_created_staff: list[str] = []

    for _, row in df.iterrows():
        raw_id = str(row.get(bio_col, "")).strip()
        if not raw_id or raw_id.lower() == "nan":
            invalid_rows += 1
            continue
        if raw_id.endswith(".0"):
            raw_id = raw_id[:-2]

        norm_id = _norm_bio_id(raw_id)
        row_name = str(row.get(name_col, "")).strip() if name_col and name_col in df.columns else ""
        if row_name.lower() == "nan":
            row_name = ""

        emp = (
            by_bio.get(raw_id.lower())
            or by_bio_stripped.get(norm_id)
            or by_code.get(raw_id.lower())
            or (by_name.get(row_name.lower()) if row_name else None)
        )
        if not emp and auto_create_missing:
            display_name = row_name.title() if row_name else f"Staff {norm_id}"
            emp = Employee(
                employee_code=f"M-{norm_id}",
                biometric_id=norm_id,
                name=display_name,
                monthly_salary=0.0,
                daily_duty_hours=8.0,
                expected_checkin="10:00",
                expected_checkout="18:00",
                weekly_off_day=2,
                date_of_joining=date(2020, 1, 1),
                status="Active",
            )
            db.add(emp)
            db.flush()
            by_bio[norm_id] = emp
            by_bio_stripped[norm_id] = emp
            by_name[display_name.lower()] = emp
            auto_created_staff.append(f"{display_name} (ID: {norm_id})")
        if not emp:
            unmapped_ids.add(raw_id)
            continue

        punches_to_add: list[tuple[datetime, Optional[str]]] = []

        if in_col and in_col in df.columns and out_col and out_col in df.columns:
            # Daily Check-in / Check-out format
            d_val = str(row.get(date_col, "")).strip() if date_col and date_col in df.columns else ""
            in_raw = str(row.get(in_col, "")).strip()
            out_raw = str(row.get(out_col, "")).strip()
            in_dt = _parse_dt(f"{d_val} {in_raw}".strip() if d_val and ":" in in_raw and len(in_raw) <= 8 else in_raw)
            out_dt = _parse_dt(f"{d_val} {out_raw}".strip() if d_val and ":" in out_raw and len(out_raw) <= 8 else out_raw)
            if in_dt:
                punches_to_add.append((in_dt, "IN"))
            if out_dt:
                punches_to_add.append((out_dt, "OUT"))
        elif ts_col and ts_col in df.columns:
            raw_ts = row.get(ts_col)
            dt = _parse_dt(raw_ts)
            if dt:
                if clock_mode == "12HR_SHIFT_INFER":
                    dt = _apply_12hr_shift_inference(dt, str(raw_ts), emp)
                ptype = str(row.get(type_col, "")).strip().upper() if type_col and type_col in df.columns else None
                punches_to_add.append((dt, ptype if ptype in ("IN", "OUT") else None))
        elif date_col and date_col in df.columns and time_col and time_col in df.columns:
            d_val = str(row.get(date_col, "")).strip()
            t_val = str(row.get(time_col, "")).strip()
            dt = _parse_dt(f"{d_val} {t_val}")
            if dt:
                if clock_mode == "12HR_SHIFT_INFER":
                    dt = _apply_12hr_shift_inference(dt, t_val, emp)
                ptype = str(row.get(type_col, "")).strip().upper() if type_col and type_col in df.columns else None
                punches_to_add.append((dt, ptype if ptype in ("IN", "OUT") else None))

        if not punches_to_add:
            invalid_rows += 1
            continue

        for punch_dt, ptype in punches_to_add:
            key = (emp.id, punch_dt)
            if key in seen_in_file:
                duplicates_skipped += 1
                continue
            seen_in_file.add(key)

            values = {
                "employee_id": emp.id,
                "device_id": device_id,
                "biometric_id_raw": raw_id,
                "punch_time": punch_dt,
                "punch_type": ptype,
                "source": "CSV_UPLOAD",
                "import_batch_id": batch_id,
                "is_sample": False,
                "created_at": datetime.now(timezone.utc),
            }

            if dialect_name == "postgresql":
                stmt = pg_insert(BiometricRawLog).values(**values).on_conflict_do_nothing(
                    index_elements=["employee_id", "punch_time"]
                )
                res = db.execute(stmt)
                was_inserted = res.rowcount > 0
            elif dialect_name == "sqlite":
                stmt = sqlite_insert(BiometricRawLog).values(**values).on_conflict_do_nothing(
                    index_elements=["employee_id", "punch_time"]
                )
                res = db.execute(stmt)
                was_inserted = res.rowcount > 0
            else:
                exists = (
                    db.query(BiometricRawLog)
                    .filter(
                        BiometricRawLog.employee_id == emp.id,
                        BiometricRawLog.punch_time == punch_dt,
                    )
                    .first()
                )
                if exists:
                    was_inserted = False
                else:
                    db.add(BiometricRawLog(**values))
                    db.flush()
                    was_inserted = True

            if not was_inserted:
                duplicates_skipped += 1
                continue

            inserted += 1

            p_date = punch_dt.date()
            if emp.id not in affected_ranges:
                affected_ranges[emp.id] = (p_date, p_date)
            else:
                mn, mx = affected_ranges[emp.id]
                affected_ranges[emp.id] = (min(mn, p_date), max(mx, p_date))

    # Even if punches were duplicates, track ranges for recalculation if file had valid rows
    if not affected_ranges and duplicates_skipped > 0:
        for _, row in df.iterrows():
            raw_id = str(row.get(bio_col, "")).strip()
            if not raw_id or raw_id.lower() == "nan":
                continue
            norm_id = _norm_bio_id(raw_id)
            emp = by_bio.get(raw_id.lower()) or by_bio_stripped.get(norm_id)
            if emp and ts_col and ts_col in df.columns:
                dt = _parse_dt(row.get(ts_col))
                if dt:
                    p_date = dt.date()
                    if emp.id not in affected_ranges:
                        affected_ranges[emp.id] = (p_date, p_date)
                    else:
                        mn, mx = affected_ranges[emp.id]
                        affected_ranges[emp.id] = (min(mn, p_date), max(mx, p_date))

    if inserted > 0:
        # Remove any sample attendance/raw logs so real CSV data is never mixed with sample data
        db.query(AttendanceRecord).filter(AttendanceRecord.is_sample == True).delete()
        db.query(BiometricRawLog).filter(BiometricRawLog.is_sample == True).delete()

    if device_id:
        dev = db.query(BiometricDevice).filter(BiometricDevice.id == device_id).first()
        if dev:
            dev.last_sync_at = datetime.utcnow()

    db.commit()

    # Recalculate full months covered by the imported data (capped at today)
    all_min: Optional[date] = None
    all_max: Optional[date] = None
    months_to_refresh: set[tuple[int, int]] = set()
    for emp_id, (d_min, d_max) in affected_ranges.items():
        all_min = d_min if all_min is None else min(all_min, d_min)
        all_max = d_max if all_max is None else max(all_max, d_max)
        emp = db.query(Employee).filter(Employee.id == emp_id).first()
        if emp:
            month_start = date(d_min.year, d_min.month, 1)
            if emp.date_of_joining > month_start:
                emp.date_of_joining = month_start
                db.commit()
            last_dom = calendar.monthrange(d_max.year, d_max.month)[1]
            month_end = min(date(d_max.year, d_max.month, last_dom), date.today())
            recalculate_employee_range(db, emp, month_start, month_end, mark_sample=False)

            # Track all (year, month) touched
            cur_ym = date(d_min.year, d_min.month, 1)
            while cur_ym <= month_end:
                months_to_refresh.add((cur_ym.year, cur_ym.month))
                if cur_ym.month == 12:
                    cur_ym = date(cur_ym.year + 1, 1, 1)
                else:
                    cur_ym = date(cur_ym.year, cur_ym.month + 1, 1)

    # Auto-refresh any DRAFT payroll runs for touched months so Payroll stays in sync
    for y, m in months_to_refresh:
        draft = db.query(PayrollRun).filter(PayrollRun.year == y, PayrollRun.month == m, PayrollRun.status == "DRAFT").first()
        if draft:
            generate_or_refresh_payroll_run(db, y, m)

    return {
        "batch_id": batch_id,
        "total_rows": len(df),
        "inserted_punches": inserted,
        "duplicates_skipped": duplicates_skipped,
        "invalid_rows": invalid_rows,
        "unmapped_biometric_ids": sorted(list(unmapped_ids)),
        "auto_created_staff": auto_created_staff,
        "employees_recalculated": len(affected_ranges),
        "date_min": str(all_min) if all_min else None,
        "date_max": str(all_max) if all_max else None,
        "imported_year": all_max.year if all_max else None,
        "imported_month": all_max.month if all_max else None,
    }
