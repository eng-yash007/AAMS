import calendar
import json
from datetime import date, datetime, timezone
from sqlalchemy.orm import Session

from app.models.models import (
    AttendanceRecord,
    Employee,
    LeaveRecord,
    OvertimeApproval,
    PayrollItem,
    PayrollRule,
    PayrollRun,
    SalaryAdjustment,
)
from app.services.attendance_engine import get_or_create_payroll_rule


def calculate_employee_monthly_payroll(
    db: Session,
    employee: Employee,
    year: int,
    month: int,
    rules: PayrollRule,
) -> dict:
    total_days_in_month = calendar.monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_date = date(year, month, total_days_in_month)

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
        .all()
    )

    # Fixed 30-day divisor by default (28, 30, or 31 day month -> always / 30)
    if rules.working_days_basis == "FIXED_30_DAYS":
        payable_working_days = max(1, rules.fixed_month_days)
    elif rules.working_days_basis == "WORKING_DAYS_EXCL_OFF":
        payable_working_days = max(
            1,
            sum(
                1
                for day in range(1, total_days_in_month + 1)
                if date(year, month, day).weekday() != employee.weekly_off_day
            ),
        )
    else:
        payable_working_days = total_days_in_month

    per_day_salary = round(employee.monthly_salary / payable_working_days, 2)
    standard_monthly_hours = payable_working_days * employee.daily_duty_hours
    per_hour_rate = round(employee.monthly_salary / max(1.0, standard_monthly_hours), 2)

    approved_leaves = (
        db.query(LeaveRecord)
        .filter(
            LeaveRecord.employee_id == employee.id,
            LeaveRecord.status == "APPROVED",
            LeaveRecord.start_date <= end_date,
            LeaveRecord.end_date >= start_date,
        )
        .all()
    )

    present_days = 0
    weekly_off_paid_days = 0
    sandwich_absent_days = 0
    absent_days = 0
    full_time_chutti_days = 0
    half_time_chutti_days = 0
    approved_leave_days = 0
    unpaid_leave_days = 0
    late_days = 0
    missing_punch_days = 0

    total_expected_minutes = 0
    total_actual_minutes = 0
    total_shortfall_minutes = 0
    deductible_shortfall_minutes = 0
    raw_overtime_minutes = 0

    for rec in records:
        if rec.late_minutes > 0:
            late_days += 1

        if rec.approved_chutti == "FULL_TIME" or rec.status == "CHUTTI_FULL":
            full_time_chutti_days += 1
            present_days += 1
            total_expected_minutes += rec.expected_minutes
            total_actual_minutes += rec.actual_minutes
        elif rec.approved_chutti == "HALF_TIME" or rec.status == "CHUTTI_HALF":
            half_time_chutti_days += 1
            total_expected_minutes += rec.expected_minutes
            total_actual_minutes += rec.actual_minutes
        elif rec.status in ("PRESENT", "LATE", "EARLY_DEPARTURE", "OVERTIME", "HALF_DAY"):
            present_days += 1
            total_expected_minutes += rec.expected_minutes
            total_actual_minutes += rec.actual_minutes
            total_shortfall_minutes += rec.shortfall_minutes
            raw_overtime_minutes += rec.overtime_minutes
            if not rec.is_disputed:
                deductible_shortfall_minutes += rec.shortfall_minutes
        elif rec.status in ("WEEKLY_OFF", "HOLIDAY"):
            weekly_off_paid_days += 1
        elif rec.status == "SANDWICH_ABSENT":
            sandwich_absent_days += 1
        elif rec.status == "ABSENT":
            absent_days += 1
        elif rec.status == "LEAVE":
            approved_leave_days += 1
            lv = next((l for l in approved_leaves if l.start_date <= rec.attendance_date <= l.end_date), None)
            if lv and lv.leave_type == "UNPAID":
                unpaid_leave_days += 1
        elif rec.status == "MISSING_PUNCH":
            missing_punch_days += 1

    # Unpaid absent days: full absent + sandwich absent + 0.5 per half-time chutti + unpaid leave
    total_unpaid_absent_days = absent_days + sandwich_absent_days + unpaid_leave_days + (0.5 * half_time_chutti_days)
    if rules.auto_deduct_missing_punch:
        total_unpaid_absent_days += missing_punch_days

    # Apply employee's free paid leaves per month
    free_leaves = max(0, getattr(employee, "free_paid_leaves_per_month", 0) or 0)
    chargeable_absent_days = max(0.0, total_unpaid_absent_days - free_leaves)

    # Paid days = present (excl. half-chutti) + paid weekly off/holiday + paid leave + 0.5*half-chutti + forgiven free leaves
    paid_leave_days_only = approved_leave_days - unpaid_leave_days
    forgiven_absent_days = min(total_unpaid_absent_days, free_leaves)
    raw_paid_days = (
        present_days
        + weekly_off_paid_days
        + paid_leave_days_only
        + (0.5 * half_time_chutti_days)
        + forgiven_absent_days
    )
    # Cap paid_days at payable_working_days (e.g. 30) so a 31-day full month pays 100% of Monthly Basic Salary
    paid_days = min(float(payable_working_days), raw_paid_days)

    # If all days of the month are paid (full month completed with 0 chargeable absences), pay exact monthly_salary
    if raw_paid_days >= total_days_in_month and chargeable_absent_days == 0:
        earned_base_salary = round(employee.monthly_salary, 2)
    else:
        earned_base_salary = round(paid_days * per_day_salary, 2)

    absence_deduction = round(chargeable_absent_days * per_day_salary, 2)

    # Check if employee is exempt from OT/Shortfall system
    is_exempt = bool(getattr(employee, "exempt_ot_shortfall", False))

    if is_exempt:
        shortfall_deduction = 0.0
        approved_ot_minutes = 0
        approved_ot_hours = 0.0
        overtime_earnings = 0.0
        net_ot_shortfall_minutes = 0
        net_ot_shortfall_adjustment = 0.0
    else:
        # Overtime minutes
        if rules.require_overtime_approval:
            ot_records = (
                db.query(OvertimeApproval)
                .filter(
                    OvertimeApproval.employee_id == employee.id,
                    OvertimeApproval.attendance_date >= start_date,
                    OvertimeApproval.attendance_date <= end_date,
                    OvertimeApproval.status == "APPROVED",
                )
                .all()
            )
            approved_ot_minutes = sum(o.approved_minutes for o in ot_records)
        else:
            approved_ot_minutes = raw_overtime_minutes

        approved_ot_hours = round(approved_ot_minutes / 60.0, 2)
        net_ot_shortfall_minutes = approved_ot_minutes - deductible_shortfall_minutes

        if rules.deduction_mode == "SLAB_10_MIN":
            # Net minutes first (e.g. 120m OT - 100m Shortfall = +20m -> +₹20)
            if net_ot_shortfall_minutes > 0:
                net_slabs = net_ot_shortfall_minutes // max(1, rules.overtime_slab_minutes)
                net_ot_shortfall_adjustment = round(net_slabs * rules.overtime_slab_amount, 2)
                overtime_earnings = net_ot_shortfall_adjustment
                shortfall_deduction = 0.0
            elif net_ot_shortfall_minutes < 0:
                net_slabs = abs(net_ot_shortfall_minutes) // max(1, rules.slab_minutes)
                shortfall_deduction = round(net_slabs * rules.slab_amount, 2)
                overtime_earnings = 0.0
                net_ot_shortfall_adjustment = -shortfall_deduction
            else:
                overtime_earnings = 0.0
                shortfall_deduction = 0.0
                net_ot_shortfall_adjustment = 0.0
        else:
            shortfall_deduction = round((deductible_shortfall_minutes / 60.0) * per_hour_rate, 2)
            overtime_earnings = round(approved_ot_hours * per_hour_rate * rules.overtime_multiplier, 2)
            net_ot_shortfall_adjustment = round(overtime_earnings - shortfall_deduction, 2)

    # Adjustments
    adjustments = (
        db.query(SalaryAdjustment)
        .filter(
            SalaryAdjustment.employee_id == employee.id,
            SalaryAdjustment.year == year,
            SalaryAdjustment.month == month,
        )
        .all()
    )
    bonus_incentives = round(
        sum(a.amount for a in adjustments if a.adjustment_type in ("BONUS", "INCENTIVE")), 2
    )
    advances_other_deductions = round(
        sum(a.amount for a in adjustments if a.adjustment_type in ("ADVANCE", "DEDUCTION")), 2
    )

    # Carry forward any negative balance (unrecovered advance) from the previous month
    prev_year = year - 1 if month == 1 else year
    prev_month = 12 if month == 1 else month - 1
    prev_run = db.query(PayrollRun).filter(PayrollRun.year == prev_year, PayrollRun.month == prev_month).first()
    carry_forward_advance = 0.0
    if prev_run:
        prev_item = (
            db.query(PayrollItem)
            .filter(PayrollItem.payroll_run_id == prev_run.id, PayrollItem.employee_id == employee.id)
            .first()
        )
        if prev_item and prev_item.net_payable_salary < 0:
            carry_forward_advance = round(abs(prev_item.net_payable_salary), 2)

    net_payable_salary = round(
        earned_base_salary
        + net_ot_shortfall_adjustment
        + bonus_incentives
        - advances_other_deductions
        - carry_forward_advance,
        2,
    )

    breakdown = {
        "working_days_basis": rules.working_days_basis,
        "payable_working_days": payable_working_days,
        "paid_days": paid_days,
        "earned_base_salary": earned_base_salary,
        "per_day_salary": per_day_salary,
        "per_hour_rate": per_hour_rate,
        "absent_days": absent_days,
        "sandwich_absent_days": sandwich_absent_days,
        "full_time_chutti_days": full_time_chutti_days,
        "half_time_chutti_days": half_time_chutti_days,
        "absence_deduction": absence_deduction,
        "deduction_mode": rules.deduction_mode,
        "deductible_shortfall_minutes": deductible_shortfall_minutes,
        "shortfall_deduction": shortfall_deduction,
        "approved_overtime_minutes": approved_ot_minutes,
        "net_ot_shortfall_minutes": net_ot_shortfall_minutes,
        "overtime_earnings": overtime_earnings,
        "net_ot_shortfall_adjustment": net_ot_shortfall_adjustment,
        "bonus_incentives": bonus_incentives,
        "advances_other_deductions": advances_other_deductions,
        "carry_forward_advance": carry_forward_advance,
        "adjustments_list": [
            {
                "id": a.id,
                "date": str(a.adjustment_date),
                "type": a.adjustment_type,
                "amount": a.amount,
                "reason": a.reason,
            }
            for a in adjustments
        ],
        "net_payable_salary": net_payable_salary,
    }

    return {
        "employee_id": employee.id,
        "monthly_basic_salary": employee.monthly_salary,
        "payable_working_days": payable_working_days,
        "present_days": present_days,
        "weekly_off_paid_days": weekly_off_paid_days,
        "sandwich_absent_days": sandwich_absent_days,
        "absent_days": absent_days,
        "half_days": half_time_chutti_days,
        "approved_leave_days": full_time_chutti_days,
        "late_days": late_days,
        "early_departure_days": 0,
        "expected_hours": round(total_expected_minutes / 60.0, 2),
        "actual_hours": round(total_actual_minutes / 60.0, 2),
        "shortfall_hours": round(total_shortfall_minutes / 60.0, 2),
        "deductible_shortfall_minutes": deductible_shortfall_minutes,
        "approved_overtime_minutes": approved_ot_minutes,
        "approved_overtime_hours": approved_ot_hours,
        "full_time_chutti_days": full_time_chutti_days,
        "half_time_chutti_days": half_time_chutti_days,
        "net_ot_shortfall_adjustment": net_ot_shortfall_adjustment,
        "per_day_salary": per_day_salary,
        "per_hour_rate": per_hour_rate,
        "absence_deduction": absence_deduction,
        "shortfall_deduction": shortfall_deduction,
        "overtime_earnings": overtime_earnings,
        "bonus_incentives": bonus_incentives,
        "advances_other_deductions": advances_other_deductions,
        "net_payable_salary": net_payable_salary,
        "calculation_breakdown": json.dumps(breakdown),
    }


def generate_or_refresh_payroll_run(db: Session, year: int, month: int) -> PayrollRun:
    existing = db.query(PayrollRun).filter(PayrollRun.year == year, PayrollRun.month == month).first()
    if existing and existing.status == "FINALIZED":
        raise ValueError(f"Payroll for {year}-{month:02d} is already FINALIZED and locked.")

    rules = get_or_create_payroll_rule(db)
    if not existing:
        existing = PayrollRun(year=year, month=month, status="DRAFT")
        db.add(existing)
        db.flush()
    else:
        db.query(PayrollItem).filter(PayrollItem.payroll_run_id == existing.id).delete()

    employees = db.query(Employee).filter(Employee.status == "Active").all()
    total_gross = 0.0
    total_deductions = 0.0
    total_overtime = 0.0
    total_net = 0.0

    for emp in employees:
        data = calculate_employee_monthly_payroll(db, emp, year, month, rules)
        item = PayrollItem(payroll_run_id=existing.id, **data)
        db.add(item)
        total_gross += data["monthly_basic_salary"]
        total_deductions += data["absence_deduction"] + data["shortfall_deduction"] + data["advances_other_deductions"]
        total_overtime += data["overtime_earnings"]
        total_net += data["net_payable_salary"]

    existing.total_gross = round(total_gross, 2)
    existing.total_deductions = round(total_deductions, 2)
    existing.total_overtime = round(total_overtime, 2)
    existing.total_net_payable = round(total_net, 2)
    db.commit()
    db.refresh(existing)
    return existing


def finalize_payroll_run(db: Session, run: PayrollRun, admin_username: str) -> PayrollRun:
    run.status = "FINALIZED"
    run.finalized_by = admin_username
    run.finalized_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(run)
    return run
