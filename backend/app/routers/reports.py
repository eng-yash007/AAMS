import calendar
from datetime import date
from typing import Optional
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_admin
from app.models.models import AdminUser, AttendanceRecord, Employee, PayrollItem, PayrollRun
from app.services.attendance_engine import get_or_create_payroll_rule
from app.services.export_service import (
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
    generate_salary_slip_pdf,
)
from app.services.payroll_engine import calculate_employee_monthly_payroll

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _build_attendance_df(
    db: Session,
    year: int,
    month: int,
    report_type: str,
    employee_id: Optional[int] = None,
) -> pd.DataFrame:
    last_day = calendar.monthrange(year, month)[1]
    start_date = date(year, month, 1)
    end_date = date(year, month, last_day)

    q = (
        db.query(AttendanceRecord, Employee)
        .join(Employee, AttendanceRecord.employee_id == Employee.id)
        .filter(
            AttendanceRecord.attendance_date >= start_date,
            AttendanceRecord.attendance_date <= end_date,
        )
    )
    if employee_id:
        q = q.filter(AttendanceRecord.employee_id == employee_id)
    if report_type == "late":
        q = q.filter(AttendanceRecord.late_minutes > 0)
    elif report_type == "early":
        q = q.filter(AttendanceRecord.early_departure_minutes > 0)
    elif report_type == "overtime":
        q = q.filter(AttendanceRecord.overtime_minutes > 0)
    elif report_type == "shortfall":
        q = q.filter(AttendanceRecord.shortfall_minutes > 0)

    rows = q.order_by(AttendanceRecord.attendance_date.asc(), Employee.employee_code.asc()).all()
    data = []
    for rec, emp in rows:
        data.append(
            {
                "Date": str(rec.attendance_date),
                "Machine ID": emp.biometric_id,
                "Name": emp.name,
                "Check-In": rec.checkin_time.strftime("%I:%M %p") if rec.checkin_time else "-",
                "Check-Out": rec.checkout_time.strftime("%I:%M %p") if rec.checkout_time else "-",
                "Expected (hrs)": round(rec.expected_minutes / 60.0, 2),
                "Actual (hrs)": round(rec.actual_minutes / 60.0, 2),
                "Overtime (mins)": rec.overtime_minutes,
                "Shortfall (mins)": rec.shortfall_minutes,
                "Approved Chutti": rec.approved_chutti or "-",
                "Status": rec.status,
                "Sandwich Deducted": "Yes" if rec.is_sandwich_deducted else "No",
            }
        )
    return pd.DataFrame(data)


@router.get("/export")
def export_report(
    report_type: str = Query(..., pattern="^(monthly_attendance|employee_attendance|payroll)$"),
    format: str = Query("xlsx", pattern="^(csv|xlsx)$"),
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    employee_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    if report_type == "payroll":
        employees = db.query(Employee).filter(Employee.status == "Active").order_by(Employee.employee_code.asc()).all()
        run = db.query(PayrollRun).filter(PayrollRun.year == year, PayrollRun.month == month).first()
        rules = get_or_create_payroll_rule(db)
        rows = []
        for emp in employees:
            item = None
            if run:
                item = (
                    db.query(PayrollItem)
                    .filter(PayrollItem.payroll_run_id == run.id, PayrollItem.employee_id == emp.id)
                    .first()
                )
            d = (
                {
                    "monthly_basic_salary": item.monthly_basic_salary,
                    "payable_working_days": item.payable_working_days,
                    "present_days": item.present_days,
                    "weekly_off_paid_days": item.weekly_off_paid_days,
                    "sandwich_absent_days": item.sandwich_absent_days,
                    "absent_days": item.absent_days,
                    "expected_hours": item.expected_hours,
                    "actual_hours": item.actual_hours,
                    "shortfall_hours": item.shortfall_hours,
                    "approved_overtime_hours": item.approved_overtime_hours,
                    "absence_deduction": item.absence_deduction,
                    "shortfall_deduction": item.shortfall_deduction,
                    "overtime_earnings": item.overtime_earnings,
                    "bonus_incentives": item.bonus_incentives,
                    "advances_other_deductions": item.advances_other_deductions,
                    "net_payable_salary": item.net_payable_salary,
                }
                if item
                else calculate_employee_monthly_payroll(db, emp, year, month, rules)
            )
            rows.append(
                {
                    "Machine ID": emp.biometric_id,
                    "Name": emp.name,
                    "Basic Salary": d["monthly_basic_salary"],
                    "Payable Days": d["payable_working_days"],
                    "Present": d["present_days"],
                    "Weekly Off (Paid)": d["weekly_off_paid_days"],
                    "Sandwich Absent": d["sandwich_absent_days"],
                    "Absent": d["absent_days"],
                    "Overtime (mins)": d.get("approved_overtime_minutes", 0),
                    "Shortfall (mins)": d.get("deductible_shortfall_minutes", 0),
                    "Overtime Pay": d["overtime_earnings"],
                    "Shortfall Deduction": d["shortfall_deduction"],
                    "Net OT/Shortfall": d.get("net_ot_shortfall_adjustment", d["overtime_earnings"] - d["shortfall_deduction"]),
                    "Absence Deduction": d["absence_deduction"],
                    "Bonuses": d["bonus_incentives"],
                    "Advances/Other": d["advances_other_deductions"],
                    "Net Payable Salary": d["net_payable_salary"],
                }
            )
        df = pd.DataFrame(rows)
    else:
        df = _build_attendance_df(db, year, month, report_type, employee_id)

    filename = f"{report_type}_{year}_{month:02d}.{format}"
    if format == "csv":
        content = dataframe_to_csv_bytes(df)
        media = "text/csv"
    else:
        content = dataframe_to_excel_bytes(df, sheet_name=report_type)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/salary-slip/{employee_id}/pdf")
def export_salary_slip_pdf(
    employee_id: int,
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    db: Session = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    run = db.query(PayrollRun).filter(PayrollRun.year == year, PayrollRun.month == month).first()
    item = None
    if run:
        item = (
            db.query(PayrollItem)
            .filter(PayrollItem.payroll_run_id == run.id, PayrollItem.employee_id == emp.id)
            .first()
        )
    if not item:
        rules = get_or_create_payroll_rule(db)
        calc = calculate_employee_monthly_payroll(db, emp, year, month, rules)
        item = PayrollItem(**calc)

    pdf_bytes = generate_salary_slip_pdf(emp, item, year, month)
    filename = f"salary_slip_{emp.employee_code}_{year}_{month:02d}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
