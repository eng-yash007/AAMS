from datetime import date, datetime
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.main import app
from app.models.models import AttendanceRecord, BiometricRawLog, Employee, PayrollRule, SalaryAdjustment
from app.services.attendance_engine import recalculate_employee_range
from app.services.biometric_importer import import_biometric_file
from app.services.payroll_engine import calculate_employee_monthly_payroll, generate_or_refresh_payroll_run


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    rule = PayrollRule(
        rule_name="DEFAULT",
        grace_period_minutes=10,
        overtime_grace_minutes=15,
        half_day_threshold_pct=50.0,
        deduction_mode="SLAB_10_MIN",
        slab_minutes=10,
        slab_amount=10.0,
        overtime_slab_minutes=10,
        overtime_slab_amount=10.0,
        overtime_multiplier=1.0,
        overtime_min_minutes=10,
        require_overtime_approval=False,
        sandwich_rule_enabled=True,
        sandwich_mode="BOTH_ADJACENT",
        working_days_basis="FIXED_30_DAYS",
        fixed_month_days=30,
    )
    db.add(rule)
    db.commit()
    yield db
    db.close()


def test_overtime_and_shortfall_10min_slabs_and_30day_divisor(db_session):
    emp = Employee(
        employee_code="M-102",
        biometric_id="102",
        name="Santoshi",
        monthly_salary=30000.0,  # / 30 = ₹1000/day
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 12, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    # 2026-12-01 (Tue): 10:20 - 17:50 -> 450 mins (30 mins shortfall -> -₹30)
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="102", punch_time=datetime(2026, 12, 1, 10, 20)))
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="102", punch_time=datetime(2026, 12, 1, 17, 50)))

    # 2026-12-03 (Thu): 10:00 - 18:50 -> 530 mins (50 mins extra - 15 mins grace = 35 mins OT -> +₹30)
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="102", punch_time=datetime(2026, 12, 3, 10, 0)))
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="102", punch_time=datetime(2026, 12, 3, 18, 50)))
    db_session.commit()

    recalculate_employee_range(db_session, emp, date(2026, 12, 1), date(2026, 12, 3))
    rule = db_session.query(PayrollRule).first()
    payroll = calculate_employee_monthly_payroll(db_session, emp, 2026, 12, rule)

    assert payroll["payable_working_days"] == 30
    assert payroll["per_day_salary"] == 1000.0
    assert payroll["deductible_shortfall_minutes"] == 30
    assert payroll["approved_overtime_minutes"] == 35
    # Net minutes = 35 OT - 30 SF = +5 mins (< 10 mins slab -> ₹0)
    assert payroll["net_ot_shortfall_adjustment"] == 0.0


def test_approved_chutti_full_and_half_time(db_session):
    emp = Employee(
        employee_code="M-103",
        biometric_id="103",
        name="Harvaz",
        monthly_salary=30000.0,  # ₹1000/day
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 12, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    db_session.add(
        AttendanceRecord(
            employee_id=emp.id,
            attendance_date=date(2026, 12, 1),
            status="CHUTTI_FULL",
            approved_chutti="FULL_TIME",
            expected_minutes=480,
            actual_minutes=240,
        )
    )
    db_session.add(
        AttendanceRecord(
            employee_id=emp.id,
            attendance_date=date(2026, 12, 3),
            status="CHUTTI_HALF",
            approved_chutti="HALF_TIME",
            expected_minutes=480,
            actual_minutes=240,
        )
    )
    db_session.commit()

    rule = db_session.query(PayrollRule).first()
    payroll = calculate_employee_monthly_payroll(db_session, emp, 2026, 12, rule)
    assert payroll["full_time_chutti_days"] == 1
    assert payroll["half_time_chutti_days"] == 1
    assert payroll["absence_deduction"] == 500.0  # 0.5 day * 1000 = 500


def test_endpoints_require_authentication():
    client = TestClient(app)
    for path in ["/api/employees", "/api/dashboard/overview", "/api/payroll/rules", "/api/audit-logs"]:
        res = client.get(path)
        assert res.status_code == 401


def test_txt_tab_separated_biometric_import(db_session):
    emp = Employee(
        employee_code="M-101",
        biometric_id="101",
        name="Jyoti",
        monthly_salary=15000.0,
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 12, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.commit()

    txt_data = (
        "Biometric ID\tPunch Time\n"
        "101\t2026-12-01 10:00:00\n"
        "101\t2026-12-01 18:00:00\n"
    ).encode("utf-8")

    res = import_biometric_file(db_session, txt_data, "attlog.txt")
    assert res["inserted_punches"] == 2
    assert res["duplicates_skipped"] == 0


def test_glog_001_txt_format_with_enno_and_leading_zeros(db_session):
    emp = Employee(
        employee_code="M-1",
        biometric_id="1",
        name="anand dubey",
        monthly_salary=15000.0,
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 12, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.commit()

    glog_data = (
        "No\tMchn\tEnNo\tName\tMode\tIOMd\tDateTime\n"
        "000001\t1\t000000001\tanand dubey\t1\t0\t2026/12/04  05:03:50\n"
        "000002\t1\t000000002\tsantoshi\t1\t0\t2026/12/04  05:07:10\n"
        "000005\t1\t000000001\tanand dubey\t1\t0\t2026/12/04  06:01:27\n"
    ).encode("utf-8")

    res = import_biometric_file(db_session, glog_data, "001_GLog.txt", auto_create_missing=True)
    assert res["inserted_punches"] == 3
    assert res["date_min"] == "2026-12-04"
    assert len(res["auto_created_staff"]) == 1  # santoshi auto-created with ID 2


def test_glog_double_tabs_import(db_session):
    double_tab_data = (
        "No\tMchn\tEnNo\tName\tMode\tIOMd\tDateTime\n"
        "000001\t1\t000000001\t\tanand dubey   \t1\t0\t2026/11/05  09:21:53\n"
        "000005\t1\t000000001\t\tanand dubey   \t1\t0\t2026/11/05  18:37:11\n"
    ).encode("utf-8")

    res = import_biometric_file(db_session, double_tab_data, "GLog_synthetic_30_days.txt", auto_create_missing=True)
    assert res["inserted_punches"] == 2
    assert res["invalid_rows"] == 0
    assert res["date_min"] == "2026-11-05"


def test_wednesday_sandwich_requires_both_tuesday_and_thursday_absent(db_session):
    emp = Employee(
        employee_code="M-10",
        biometric_id="10",
        name="Test Staff",
        monthly_salary=30000.0,
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,  # Wednesday
        date_of_joining=date(2026, 11, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    # Week 1: Tue Nov 3 absent, Thu Nov 5 present -> Wed Nov 4 MUST remain WEEKLY_OFF (paid)
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="10", punch_time=datetime(2026, 11, 5, 10, 0)))
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="10", punch_time=datetime(2026, 11, 5, 18, 0)))
    # Week 2: Tue Nov 10 absent AND Thu Nov 12 absent -> Wed Nov 11 MUST become SANDWICH_ABSENT
    db_session.commit()

    recalculate_employee_range(db_session, emp, date(2026, 11, 3), date(2026, 11, 12))
    wed1 = db_session.query(AttendanceRecord).filter_by(employee_id=emp.id, attendance_date=date(2026, 11, 4)).first()
    wed2 = db_session.query(AttendanceRecord).filter_by(employee_id=emp.id, attendance_date=date(2026, 11, 11)).first()
    assert wed1.status == "WEEKLY_OFF"
    assert wed2.status == "SANDWICH_ABSENT"


def test_duplicate_punches_within_same_file_and_across_imports(db_session):
    emp = Employee(
        employee_code="M-1",
        biometric_id="1",
        name="anand dubey",
        monthly_salary=20000.0,
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 11, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.commit()

    # Exact duplicate rows inside the same uploaded file + one unique row
    dup_file = (
        "No\tMchn\tEnNo\tName\tMode\tIOMd\tDateTime\n"
        "000001\t1\t000000001\tanand dubey\t1\t0\t2026/11/02  10:00:00\n"
        "000002\t1\t000000001\tanand dubey\t1\t0\t2026/11/02  10:00:00\n"
        "000003\t1\t000000001\tanand dubey\t1\t0\t2026/11/02  10:00:00\n"
        "000004\t1\t000000001\tanand dubey\t1\t0\t2026/11/02  18:00:00\n"
    ).encode("utf-8")

    res1 = import_biometric_file(db_session, dup_file, "dup_test.txt")
    assert res1["total_rows"] == 4
    assert res1["inserted_punches"] == 2
    assert res1["duplicates_skipped"] == 2
    assert res1["invalid_rows"] == 0

    # Re-importing the same file skips all 4 as duplicates without crashing
    res2 = import_biometric_file(db_session, dup_file, "dup_test.txt")
    assert res2["inserted_punches"] == 0
    assert res2["duplicates_skipped"] == 4


def test_partial_month_4_days_prorata_salary(db_session):
    emp = Employee(
        employee_code="M-1",
        biometric_id="1",
        name="Anand Dubey",
        monthly_salary=30000.0,  # ₹1000/day
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 12, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    # Only 4 days elapsed in Dec 2026 (Dec 1-4): 3 present + 1 Wednesday paid off = 4 paid days -> ₹4000
    for d in [1, 3, 4]:
        db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="1", punch_time=datetime(2026, 12, d, 10, 0)))
        db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="1", punch_time=datetime(2026, 12, d, 18, 0)))
    db_session.commit()

    recalculate_employee_range(db_session, emp, date(2026, 12, 1), date(2026, 12, 4))
    rule = db_session.query(PayrollRule).first()
    payroll = calculate_employee_monthly_payroll(db_session, emp, 2026, 12, rule)
    assert payroll["net_payable_salary"] == 4000.0


def test_net_ot_minus_shortfall_minutes_first(db_session):
    emp = Employee(
        employee_code="M-11",
        biometric_id="11",
        name="Net Test",
        monthly_salary=30000.0,
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 11, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    # Day 1 (Tue Nov 3): 100 mins shortfall (10:00 - 16:20 = 380 mins vs 480)
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="11", punch_time=datetime(2026, 11, 3, 10, 0)))
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="11", punch_time=datetime(2026, 11, 3, 16, 20)))

    # Day 2 (Thu Nov 5): 135 mins extra - 15 mins grace = 120 mins countable OT (10:00 - 20:15 = 615 mins)
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="11", punch_time=datetime(2026, 11, 5, 10, 0)))
    db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="11", punch_time=datetime(2026, 11, 5, 20, 15)))
    db_session.commit()

    recalculate_employee_range(db_session, emp, date(2026, 11, 3), date(2026, 11, 5))
    rule = db_session.query(PayrollRule).first()
    payroll = calculate_employee_monthly_payroll(db_session, emp, 2026, 11, rule)

    assert payroll["deductible_shortfall_minutes"] == 100
    assert payroll["approved_overtime_minutes"] == 120
    # 120m OT - 100m SF = +20m net -> +₹20
    assert payroll["net_ot_shortfall_adjustment"] == 20.0


def test_negative_salary_and_advance_carry_forward_to_next_month(db_session):
    emp = Employee(
        employee_code="M-12",
        biometric_id="12",
        name="Advance Test",
        monthly_salary=4500.0,  # Full month = ₹4500
        daily_duty_hours=8.0,
        expected_checkin="10:00",
        expected_checkout="18:00",
        weekly_off_day=2,
        date_of_joining=date(2026, 11, 1),
        status="Active",
    )
    db_session.add(emp)
    db_session.flush()

    # Nov 2026: all 30 days present/weekly off -> earned = ₹4500
    for d in range(1, 31):
        if date(2026, 11, d).weekday() == 2:
            continue
        db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="12", punch_time=datetime(2026, 11, d, 10, 0)))
        db_session.add(BiometricRawLog(employee_id=emp.id, biometric_id_raw="12", punch_time=datetime(2026, 11, d, 18, 0)))

    # Advance 5000 + extra 2000 paid = 7000 total advance in Nov
    db_session.add(SalaryAdjustment(employee_id=emp.id, adjustment_date=date(2026, 11, 10), year=2026, month=11, adjustment_type="ADVANCE", amount=5000.0, reason="Advance", created_by="admin"))
    db_session.add(SalaryAdjustment(employee_id=emp.id, adjustment_date=date(2026, 11, 28), year=2026, month=11, adjustment_type="ADVANCE", amount=2000.0, reason="Extra given", created_by="admin"))
    db_session.commit()

    recalculate_employee_range(db_session, emp, date(2026, 11, 1), date(2026, 11, 30))
    run_nov = generate_or_refresh_payroll_run(db_session, 2026, 11)
    assert run_nov.items[0].net_payable_salary == -2500.0  # 4500 - 7000 = -2500

    # Dec 2026: 30 days full (simulate all 30 days present/off in Dec using records)
    for d in range(1, 31):
        db_session.add(AttendanceRecord(employee_id=emp.id, attendance_date=date(2026, 12, d), status="PRESENT", expected_minutes=480, actual_minutes=480))
    db_session.commit()

    rule = db_session.query(PayrollRule).first()
    dec_calc = calculate_employee_monthly_payroll(db_session, emp, 2026, 12, rule)
    # Dec earned 4500 - carry forward 2500 = 2000
    assert dec_calc["net_payable_salary"] == 2000.0
