"use client";

import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { apiDownload, apiFetch } from "@/lib/api";
import { useActivePeriod } from "@/lib/period";

const REPORTS = [
  { key: "monthly_attendance", title: "Complete Monthly Attendance Report", desc: "All staff daily check-in, check-out, OT, shortfall & status" },
  { key: "employee_attendance", title: "Individual Staff Attendance Report", desc: "Detailed monthly log for a single staff member" },
  { key: "payroll", title: "Monthly Payroll Report", desc: "Complete salary statement with OT/shortfall & net payable salary" },
];

export default function ReportsPage() {
  const { year, month, setYear, setMonth } = useActivePeriod();
  const [employees, setEmployees] = useState<any[]>([]);
  const [selectedEmp, setSelectedEmp] = useState<string>("");

  useEffect(() => {
    apiFetch<any[]>("/api/employees")
      .then((list) => {
        setEmployees(list);
        if (list.length > 0) setSelectedEmp(String(list[0].id));
      })
      .catch(console.error);
  }, []);

  const downloadReport = (reportType: string, format: "xlsx" | "csv") => {
    const qs = new URLSearchParams({
      report_type: reportType,
      format,
      year: String(year),
      month: String(month),
    });
    if (reportType === "employee_attendance" && selectedEmp) {
      qs.set("employee_id", selectedEmp);
    }
    apiDownload(`/api/reports/export?${qs.toString()}`, `${reportType}_${year}_${month}.${format}`);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports & Exports</h1>
          <p className="text-sm text-slate-500">Download Excel (.xlsx), CSV, and PDF Salary Slips</p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-medium"
          >
            {Array.from({ length: 12 }, (_, i) => (
              <option key={i + 1} value={i + 1}>
                {new Date(2000, i, 1).toLocaleString("en", { month: "long" })}
              </option>
            ))}
          </select>
          <select
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm font-medium"
          >
            {[2024, 2025, 2026, 2027].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* PDF Slip */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <FileText className="h-5 w-5 text-indigo-600" />
          <div>
            <div className="text-sm font-bold text-slate-900">Individual Staff PDF Salary Slip</div>
            <div className="text-xs text-slate-500">Select staff to download their PDF salary slip</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedEmp}
            onChange={(e) => setSelectedEmp(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            {employees.map((e) => (
              <option key={e.id} value={e.id}>
                {e.name} (Machine ID: {e.biometric_id})
              </option>
            ))}
          </select>
          <button
            onClick={() =>
              selectedEmp &&
              apiDownload(
                `/api/reports/salary-slip/${selectedEmp}/pdf?year=${year}&month=${month}`,
                `salary_slip_${selectedEmp}_${year}_${month}.pdf`
              )
            }
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
          >
            <Download className="h-4 w-4" /> Download PDF Slip
          </button>
        </div>
      </div>

      {/* Report Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {REPORTS.map((r) => (
          <div key={r.key} className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="h-10 w-10 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center shrink-0">
                <FileSpreadsheet className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">{r.title}</h2>
                <p className="text-xs text-slate-500 mt-0.5">{r.desc}</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => downloadReport(r.key, "xlsx")}
                className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-700 text-xs font-semibold"
              >
                <Download className="h-3.5 w-3.5" /> Excel (.xlsx)
              </button>
              <button
                onClick={() => downloadReport(r.key, "csv")}
                className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold"
              >
                <Download className="h-3.5 w-3.5" /> CSV (.csv)
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
