import calendar
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models.models import AdminUser, AttendanceRecord, Employee, PayrollItem, PayrollRun
from app.services.attendance_engine import get_or_create_payroll_rule
from app.services.payroll_engine import calculate_employee_monthly_payroll

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/latest-period")
def get_latest_period(
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    latest = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.is_sample == False)
        .order_by(AttendanceRecord.attendance_date.desc())
        .first()
    )
    if not latest:
        latest = (
            db.query(AttendanceRecord)
            .order_by(AttendanceRecord.attendance_date.desc())
            .first()
        )
    ref = latest.attendance_date if latest else date.today()
    return {"year": ref.year, "month": ref.month}


@router.get("/overview")
def get_dashboard_overview(
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    today = date.today()
    y = year or today.year
    m = month or today.month
    last_day = calendar.monthrange(y, m)[1]
    start_date = date(y, m, 1)
    end_date = date(y, m, last_day)

    employees = db.query(Employee).filter(Employee.status == "Active").all()
    total_employees = len(employees)

    records = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
        .all()
    )

    dates_with_records = sorted({r.attendance_date for r in records})
    ref_day = today if (start_date <= today <= end_date and today in dates_with_records) else (dates_with_records[-1] if dates_with_records else today)

    today_recs = [r for r in records if r.attendance_date == ref_day]
    present_today = sum(
        1 for r in today_recs if r.status in ("PRESENT", "LATE", "OVERTIME", "CHUTTI_FULL", "CHUTTI_HALF")
    )
    absent_today = sum(1 for r in today_recs if r.status in ("ABSENT", "SANDWICH_ABSENT"))

    run = db.query(PayrollRun).filter(PayrollRun.year == y, PayrollRun.month == m).first()
    rules = get_or_create_payroll_rule(db)
    if run:
        est_payroll = run.total_net_payable
        payroll_items_map = {
            item.employee_id: item
            for item in db.query(PayrollItem).filter(PayrollItem.payroll_run_id == run.id).all()
        }
    else:
        payroll_items_map = {}
        est_payroll = 0.0
        for emp in employees:
            calc = calculate_employee_monthly_payroll(db, emp, y, m, rules)
            payroll_items_map[emp.id] = calc
            est_payroll += calc["net_payable_salary"]
        est_payroll = round(est_payroll, 2)

    employee_working_hours = []
    overtime_vs_shortfall = []
    payroll_distribution = []

    for emp in employees:
        emp_recs = [r for r in records if r.employee_id == emp.id]
        actual_h = round(sum(r.actual_minutes for r in emp_recs) / 60.0, 2)
        expected_h = round(
            sum(r.expected_minutes for r in emp_recs if not r.is_weekly_off and r.status not in ("HOLIDAY", "LEAVE")) / 60.0,
            2,
        )
        ot_h = round(sum(r.overtime_minutes for r in emp_recs) / 60.0, 2)
        sf_h = round(sum(r.shortfall_minutes for r in emp_recs) / 60.0, 2)

        employee_working_hours.append({"name": emp.name, "actual": actual_h, "expected": expected_h})
        overtime_vs_shortfall.append({"name": emp.name, "overtime": ot_h, "shortfall": sf_h})

        p_item = payroll_items_map.get(emp.id)
        if p_item:
            net = p_item.net_payable_salary if hasattr(p_item, "net_payable_salary") else p_item["net_payable_salary"]
            if hasattr(p_item, "calculation_breakdown"):
                import json
                bd = json.loads(p_item.calculation_breakdown or "{}")
                earned = bd.get("earned_base_salary", emp.monthly_salary)
            else:
                bd = json.loads(p_item.get("calculation_breakdown") or "{}")
                earned = bd.get("earned_base_salary", emp.monthly_salary)
            change = round(net - earned, 2)
            payroll_distribution.append(
                {
                    "name": emp.name,
                    "basic": round(earned, 2),
                    "change": change,
                    "net": round(net, 2),
                }
            )

    return {
        "year": y,
        "month": m,
        "reference_date": ref_day,
        "cards": {
            "total_employees": total_employees,
            "present_today": present_today,
            "absent_today": absent_today,
            "estimated_monthly_payroll": est_payroll,
        },
        "charts": {
            "employee_working_hours": employee_working_hours,
            "overtime_vs_shortfall": overtime_vs_shortfall,
            "payroll_distribution": payroll_distribution,
        },
    }
