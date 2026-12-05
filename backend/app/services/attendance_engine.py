import calendar
from datetime import date, datetime, time, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from app.models.models import (
    AttendanceRecord,
    BiometricRawLog,
    Employee,
    Holiday,
    LeaveRecord,
    OvertimeApproval,
    PayrollRule,
)


def get_or_create_payroll_rule(db: Session) -> PayrollRule:
    rule = db.query(PayrollRule).filter(PayrollRule.rule_name == "DEFAULT").first()
    if not rule:
        rule = PayrollRule(rule_name="DEFAULT")
        db.add(rule)
        db.commit()
        db.refresh(rule)
    return rule


def _parse_hhmm(hhmm: str) -> time:
    parts = hhmm.strip().split(":")
    return time(int(parts[0]), int(parts[1]))


def calculate_metrics_from_punches(
    employee: Employee,
    target_date: date,
    checkin: Optional[datetime],
    checkout: Optional[datetime],
    rules: PayrollRule,
) -> dict:
    expected_minutes = int(round(employee.daily_duty_hours * 60))
    exp_in_dt = datetime.combine(target_date, _parse_hhmm(employee.expected_checkin))
    exp_out_dt = datetime.combine(target_date, _parse_hhmm(employee.expected_checkout))
    if exp_out_dt <= exp_in_dt:
        exp_out_dt += timedelta(days=1)

    if checkin is None:
        return {
            "expected_minutes": expected_minutes,
            "actual_minutes": 0,
            "late_minutes": 0,
            "early_departure_minutes": 0,
            "overtime_minutes": 0,
            "shortfall_minutes": 0,
            "status": "ABSENT",
        }

    if checkout is None:
        raw_late = max(0, int((checkin - exp_in_dt).total_seconds() // 60))
        late_minutes = raw_late if raw_late > rules.grace_period_minutes else 0
        return {
            "expected_minutes": expected_minutes,
            "actual_minutes": 0,
            "late_minutes": late_minutes,
            "early_departure_minutes": 0,
            "overtime_minutes": 0,
            "shortfall_minutes": 0,
            "status": "MISSING_PUNCH",
        }

    # First-In, Last-Out calculation
    actual_minutes = max(0, int((checkout - checkin).total_seconds() // 60))

    if getattr(employee, "exempt_ot_shortfall", False):
        return {
            "expected_minutes": expected_minutes,
            "actual_minutes": actual_minutes,
            "late_minutes": 0,
            "early_departure_minutes": 0,
            "overtime_minutes": 0,
            "shortfall_minutes": 0,
            "status": "PRESENT",
        }

    raw_late = max(0, int((checkin - exp_in_dt).total_seconds() // 60))
    late_minutes = raw_late if raw_late > rules.grace_period_minutes else 0
    early_departure_minutes = max(0, int((exp_out_dt - checkout).total_seconds() // 60))
    shortfall_minutes = max(0, expected_minutes - actual_minutes)
    raw_overtime = max(0, actual_minutes - expected_minutes)
    ot_grace = getattr(rules, "overtime_grace_minutes", 15) or 0
    overtime_minutes = (raw_overtime - ot_grace) if raw_overtime > ot_grace else 0

    if overtime_minutes > 0:
        status = "OVERTIME"
    elif late_minutes > 0:
        status = "LATE"
    else:
        status = "PRESENT"

    return {
        "expected_minutes": expected_minutes,
        "actual_minutes": actual_minutes,
        "late_minutes": late_minutes,
        "early_departure_minutes": early_departure_minutes,
        "overtime_minutes": overtime_minutes,
        "shortfall_minutes": shortfall_minutes,
        "status": status,
    }


def recalculate_employee_range(
    db: Session,
    employee: Employee,
    start_date: date,
    end_date: date,
    mark_sample: bool = False,
):
    rules = get_or_create_payroll_rule(db)

    # Fetch holidays in range
    holidays = {
        h.holiday_date: h
        for h in db.query(Holiday)
        .filter(Holiday.holiday_date >= start_date, Holiday.holiday_date <= end_date)
        .all()
    }

    # Fetch approved leaves in range
    leaves = (
        db.query(LeaveRecord)
        .filter(
            LeaveRecord.employee_id == employee.id,
            LeaveRecord.status == "APPROVED",
            LeaveRecord.start_date <= end_date,
            LeaveRecord.end_date >= start_date,
        )
        .all()
    )

    # Fetch raw punches in range (+1 day morning buffer for overnight shifts)
    raw_start = datetime.combine(start_date, time.min)
    raw_end = datetime.combine(end_date + timedelta(days=1), time(12, 0))
    raw_logs = (
        db.query(BiometricRawLog)
        .filter(
            BiometricRawLog.employee_id == employee.id,
            BiometricRawLog.punch_time >= raw_start,
            BiometricRawLog.punch_time <= raw_end,
        )
        .order_by(BiometricRawLog.punch_time.asc())
        .all()
    )

    punches_by_date: dict[date, list[BiometricRawLog]] = {}
    for log in raw_logs:
        d = log.punch_time.date()
        punches_by_date.setdefault(d, []).append(log)

    is_overnight = _parse_hhmm(employee.expected_checkout) <= _parse_hhmm(employee.expected_checkin)

    today = date.today()
    effective_end = min(end_date, today)

    # Delete any accidental future-dated attendance records (> today)
    db.query(AttendanceRecord).filter(
        AttendanceRecord.employee_id == employee.id,
        AttendanceRecord.attendance_date > today,
    ).delete()

    cur = start_date
    records_by_date: dict[date, AttendanceRecord] = {}
    while cur <= effective_end:
        if cur < employee.date_of_joining:
            cur += timedelta(days=1)
            continue

        existing = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.employee_id == employee.id,
                AttendanceRecord.attendance_date == cur,
            )
            .first()
        )

        # Preserve manually corrected records unless we just need sandwich pass
        if existing and existing.is_manually_corrected:
            records_by_date[cur] = existing
            cur += timedelta(days=1)
            continue

        day_punches = punches_by_date.get(cur, [])
        checkin: Optional[datetime] = None
        checkout: Optional[datetime] = None
        punch_count = len(day_punches)
        is_sample = any(p.is_sample for p in day_punches) or mark_sample

        if punch_count == 1:
            checkin = day_punches[0].punch_time
            if is_overnight:
                next_day_punches = [
                    p for p in punches_by_date.get(cur + timedelta(days=1), [])
                    if p.punch_time.hour < 12
                ]
                if next_day_punches:
                    checkout = next_day_punches[0].punch_time
        elif punch_count >= 2:
            checkin = day_punches[0].punch_time
            checkout = day_punches[-1].punch_time

        expected_minutes = int(round(employee.daily_duty_hours * 60))

        # Check Holiday / Leave / Weekly Off
        on_leave = next((lv for lv in leaves if lv.start_date <= cur <= lv.end_date), None)
        is_weekly_off = cur.weekday() == employee.weekly_off_day

        if cur in holidays and punch_count == 0:
            metrics = {
                "expected_minutes": expected_minutes,
                "actual_minutes": 0,
                "late_minutes": 0,
                "early_departure_minutes": 0,
                "overtime_minutes": 0,
                "shortfall_minutes": 0,
                "status": "HOLIDAY",
            }
        elif on_leave and punch_count == 0:
            metrics = {
                "expected_minutes": expected_minutes,
                "actual_minutes": 0,
                "late_minutes": 0,
                "early_departure_minutes": 0,
                "overtime_minutes": 0,
                "shortfall_minutes": 0,
                "status": "LEAVE",
            }
        elif is_weekly_off and punch_count == 0:
            metrics = {
                "expected_minutes": expected_minutes,
                "actual_minutes": 0,
                "late_minutes": 0,
                "early_departure_minutes": 0,
                "overtime_minutes": 0,
                "shortfall_minutes": 0,
                "status": "WEEKLY_OFF",
            }
        else:
            metrics = calculate_metrics_from_punches(employee, cur, checkin, checkout, rules)

        if not existing:
            existing = AttendanceRecord(
                employee_id=employee.id,
                attendance_date=cur,
            )
            db.add(existing)

        existing.checkin_time = checkin
        existing.checkout_time = checkout
        existing.punch_count = punch_count
        existing.expected_minutes = metrics["expected_minutes"]
        existing.actual_minutes = metrics["actual_minutes"]
        existing.late_minutes = metrics["late_minutes"]
        existing.early_departure_minutes = metrics["early_departure_minutes"]
        existing.overtime_minutes = metrics["overtime_minutes"]
        existing.shortfall_minutes = metrics["shortfall_minutes"]
        existing.status = metrics["status"]
        existing.is_weekly_off = is_weekly_off
        existing.is_sandwich_deducted = False
        existing.is_sample = is_sample

        # Upsert OvertimeApproval if overtime > 0
        if metrics["overtime_minutes"] > 0:
            ot = (
                db.query(OvertimeApproval)
                .filter(
                    OvertimeApproval.employee_id == employee.id,
                    OvertimeApproval.attendance_date == cur,
                )
                .first()
            )
            if not ot:
                ot = OvertimeApproval(
                    employee_id=employee.id,
                    attendance_date=cur,
                    overtime_minutes=metrics["overtime_minutes"],
                    status="PENDING" if rules.require_overtime_approval else "APPROVED",
                    approved_minutes=0 if rules.require_overtime_approval else metrics["overtime_minutes"],
                )
                db.add(ot)
            elif ot.status == "PENDING":
                ot.overtime_minutes = metrics["overtime_minutes"]

        records_by_date[cur] = existing
        cur += timedelta(days=1)

    db.flush()

    # Apply Sandwich Rule for Weekly Offs (e.g. Wednesday off: if Tuesday OR Thursday absent -> Wednesday becomes SANDWICH_ABSENT)
    apply_sandwich_rule(db, employee, start_date, effective_end, rules)
    db.commit()


def apply_sandwich_rule(
    db: Session,
    employee: Employee,
    start_date: date,
    end_date: date,
    rules: PayrollRule,
):
    # Fetch slightly wider range to check adjacent days at month boundaries
    wide_start = start_date - timedelta(days=1)
    wide_end = end_date + timedelta(days=1)
    recs = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.attendance_date >= wide_start,
            AttendanceRecord.attendance_date <= wide_end,
        )
        .all()
    )
    by_date = {r.attendance_date: r for r in recs}

    for d, rec in by_date.items():
        if d < start_date or d > end_date:
            continue
        if not rec.is_weekly_off or rec.punch_count > 0 or rec.is_manually_corrected:
            continue

        if not rules.sandwich_rule_enabled:
            rec.status = "WEEKLY_OFF"
            rec.is_sandwich_deducted = False
            continue

        prev_rec = by_date.get(d - timedelta(days=1))
        next_rec = by_date.get(d + timedelta(days=1))
        # Use only original ABSENT status (never derived SANDWICH_ABSENT) to prevent chain deductions
        prev_absent = prev_rec is not None and prev_rec.status == "ABSENT"
        next_absent = next_rec is not None and next_rec.status == "ABSENT"

        if rules.sandwich_mode == "BOTH_ADJACENT":
            is_sandwich = prev_absent and next_absent
        else:  # ANY_ADJACENT (default: Tuesday OR Thursday absent)
            is_sandwich = prev_absent or next_absent

        if is_sandwich:
            rec.status = "SANDWICH_ABSENT"
            rec.is_sandwich_deducted = True
            rec.notes = "Sandwich Rule: Adjacent day absent, weekly off marked unpaid"
        else:
            rec.status = "WEEKLY_OFF"
            rec.is_sandwich_deducted = False
            if rec.notes and rec.notes.startswith("Sandwich Rule:"):
                rec.notes = None


def recalculate_month_for_all_employees(db: Session, year: int, month: int):
    last_day = calendar.monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day)
    employees = db.query(Employee).filter(Employee.status == "Active").all()
    for emp in employees:
        recalculate_employee_range(db, emp, start_date, end_date)
