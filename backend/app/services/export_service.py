import calendar
import io
import json
from typing import Any
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Report") -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    buf.seek(0)
    return buf.read()


def generate_salary_slip_pdf(employee: Any, payroll_item: Any, year: int, month: int) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements = []

    month_name = calendar.month_name[month]
    elements.append(Paragraph("<b>MAMA MURLIWALA</b>", styles["Title"]))
    elements.append(Paragraph(f"Salary Slip — <b>{month_name} {year}</b>", styles["Heading2"]))
    elements.append(Spacer(1, 12))

    # Employee Info Table
    emp_data = [
        ["Staff Name:", employee.name, "Machine ID:", employee.biometric_id],
        ["Daily Duty Hours:", f"{employee.daily_duty_hours} hrs", "Expected Shift:", f"{employee.expected_checkin} - {employee.expected_checkout}"],
        ["Monthly Basic Salary:", f"INR {payroll_item.monthly_basic_salary:,.2f}", "Salary Basis:", f"/{payroll_item.payable_working_days} days (INR {payroll_item.per_day_salary:,.2f}/day)"],
    ]
    emp_table = Table(emp_data, colWidths=[125, 135, 125, 135])
    emp_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(emp_table)
    elements.append(Spacer(1, 14))

    # Attendance Summary Table
    elements.append(Paragraph("<b>Attendance Summary</b>", styles["Heading3"]))
    att_data = [
        ["Present Days", "Weekly Off (Paid)", "Sandwich Absent", "Absent Days", "Chutti (Half)", "Overtime (mins)", "Shortfall (mins)"],
        [
            str(payroll_item.present_days),
            str(payroll_item.weekly_off_paid_days),
            str(payroll_item.sandwich_absent_days),
            str(payroll_item.absent_days),
            str(getattr(payroll_item, "half_time_chutti_days", 0)),
            f"{getattr(payroll_item, 'approved_overtime_minutes', 0)} mins",
            f"{payroll_item.deductible_shortfall_minutes} mins",
        ],
    ]
    att_table = Table(att_data, colWidths=[74] * 7)
    att_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(att_table)
    elements.append(Spacer(1, 14))

    # Earnings & Deductions Table
    elements.append(Paragraph("<b>Salary Calculation Breakdown</b>", styles["Heading3"]))
    breakdown = json.loads(payroll_item.calculation_breakdown or "{}")
    ot_mins = getattr(payroll_item, "approved_overtime_minutes", 0)
    net_ot_sf = getattr(payroll_item, "net_ot_shortfall_adjustment", payroll_item.overtime_earnings - payroll_item.shortfall_deduction)
    carry_fwd = breakdown.get("carry_forward_advance", 0.0)
    net_val = payroll_item.net_payable_salary
    net_str = f"INR {net_val:,.2f}" if net_val >= 0 else f"- INR {abs(net_val):,.2f} (Advance Bal.)"
    calc_rows = [
        ["Component", "Details / Formula", "Amount (INR)"],
        ["Monthly Basic Salary", f"Per-Day: INR {payroll_item.per_day_salary:,.2f} (Salary / 30)", f"{payroll_item.monthly_basic_salary:,.2f}"],
        ["Overtime Pay", f"{ot_mins} mins (INR 10 per 10 mins)", f"+ {payroll_item.overtime_earnings:,.2f}"],
        ["Shortfall Deduction", f"{payroll_item.deductible_shortfall_minutes} mins (INR 10 per 10 mins)", f"- {payroll_item.shortfall_deduction:,.2f}"],
        ["Net OT / Shortfall", "Overtime Pay minus Shortfall Deduction", f"{'+' if net_ot_sf >= 0 else '-'} {abs(net_ot_sf):,.2f}"],
        ["Absence & Chutti Ded.", f"{payroll_item.absent_days + payroll_item.sandwich_absent_days} absent + {getattr(payroll_item, 'half_time_chutti_days', 0)} half-chutti", f"- {payroll_item.absence_deduction:,.2f}"],
        ["Bonus / Incentives", "Approved bonuses & incentives", f"+ {payroll_item.bonus_incentives:,.2f}"],
        ["Advances / Other Ded.", "Salary advances & manual deductions", f"- {payroll_item.advances_other_deductions:,.2f}"],
        ["Prev. Month Advance Bal.", "Carried forward from previous month", f"- {carry_fwd:,.2f}"],
        ["TOTAL PAYABLE SALARY", "Final Take-Home Pay", net_str],
    ]
    calc_table = Table(calc_rows, colWidths=[150, 240, 130])
    calc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#ECFDF5")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(calc_table)

    adj_list = breakdown.get("adjustments_list", [])
    if adj_list:
        elements.append(Spacer(1, 14))
        elements.append(Paragraph("<b>Advances / Bonuses Details (With Date)</b>", styles["Heading3"]))
        adj_rows = [["Date", "Type", "Reason", "Amount (INR)"]]
        for a in adj_list:
            sign = "+" if a["type"] in ("BONUS", "INCENTIVE") else "-"
            adj_rows.append([a["date"], a["type"], a["reason"], f"{sign} {a['amount']:,.2f}"])
        adj_table = Table(adj_rows, colWidths=[90, 90, 230, 110])
        adj_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(adj_table)

    elements.append(Spacer(1, 18))
    elements.append(Paragraph("This is a system-generated salary slip.", styles["Italic"]))

    doc.build(elements)
    buf.seek(0)
    return buf.read()
