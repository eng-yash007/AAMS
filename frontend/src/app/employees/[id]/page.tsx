"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Download } from "lucide-react";
import { apiDownload, apiFetch } from "@/lib/api";
import { useActivePeriod } from "@/lib/period";
import { fmtHHMM12, fmtTime12 } from "@/lib/time";

const STATUS_STYLE: Record<string, { bg: string; label: string }> = {
  PRESENT: { bg: "bg-emerald-100 text-emerald-800 border-emerald-200", label: "Present" },
  ABSENT: { bg: "bg-rose-100 text-rose-800 border-rose-200", label: "Absent" },
  SANDWICH_ABSENT: { bg: "bg-rose-200 text-rose-900 border-rose-300", label: "Sandwich Absent" },
  LATE: { bg: "bg-amber-100 text-amber-800 border-amber-200", label: "Late" },
  OVERTIME: { bg: "bg-blue-100 text-blue-800 border-blue-200", label: "Overtime" },
  WEEKLY_OFF: { bg: "bg-slate-200 text-slate-700 border-slate-300", label: "Weekly Off" },
  HOLIDAY: { bg: "bg-slate-200 text-slate-700 border-slate-300", label: "Holiday" },
  CHUTTI_FULL: { bg: "bg-purple-100 text-purple-800 border-purple-200", label: "Chutti (Full)" },
  CHUTTI_HALF: { bg: "bg-orange-100 text-orange-800 border-orange-200", label: "Chutti (Half)" },
  MISSING_PUNCH: { bg: "bg-amber-50 text-amber-900 border-amber-300", label: "Missing Punch" },
};

function fmtMins(m: number) {
  if (!m) return "0m";
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return h > 0 ? `${h}h ${rem}m` : `${rem}m`;
}

export default function EmployeeDetailPage({ params }: { params: { id: string } }) {
  const { year, month, setYear, setMonth, ready } = useActivePeriod();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    if (!ready) return;
    apiFetch(`/api/attendance/employee/${params.id}/summary?year=${year}&month=${month}`)
      .then(setData)
      .catch(console.error);
  }, [params.id, year, month, ready]);

  if (!data) {
    return <div className="p-8 text-sm text-slate-500">Loading staff attendance...</div>;
  }

  const { employee, summary, records } = data;
  const daysInMonth = new Date(year, month, 0).getDate();
  const firstWeekday = (new Date(year, month - 1, 1).getDay() + 6) % 7;
  const recByDay: Record<number, any> = {};
  records.forEach((r: any) => {
    const d = Number(r.attendance_date.split("-")[2]);
    recByDay[d] = r;
  });

  const summaryItems = [
    { label: "Present Days", value: summary.present_days },
    { label: "Absent Days", value: `${summary.absent_days} (${summary.sandwich_absent_days} sandwich)` },
    { label: "Approved Chutti", value: `${summary.full_time_chutti_days} Full · ${summary.half_time_chutti_days} Half` },
    { label: "Total Working Hours", value: `${summary.total_working_hours} / ${summary.total_expected_hours} hrs` },
    ...(employee.exempt_ot_shortfall
      ? [{ label: "OT / Shortfall", value: "Exempt (Fixed)" }]
      : [
          { label: "Total Overtime", value: `${summary.total_overtime_minutes} mins` },
          { label: "Total Shortfall", value: `${summary.total_shortfall_minutes} mins` },
        ]),
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/employees" className="p-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50">
            <ArrowLeft className="h-4 w-4 text-slate-600" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              {employee.name} (Machine ID: {employee.biometric_id})
            </h1>
            <p className="text-sm text-slate-500">
              {employee.daily_duty_hours} hrs/day ({fmtHHMM12(employee.expected_checkin)} – {fmtHHMM12(employee.expected_checkout)}) · Salary: ₹
              {employee.monthly_salary.toLocaleString("en-IN")}
            </p>
          </div>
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
          <button
            onClick={() =>
              apiDownload(
                `/api/reports/salary-slip/${employee.id}/pdf?year=${year}&month=${month}`,
                `salary_slip_${employee.biometric_id}_${year}_${month}.pdf`
              )
            }
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
          >
            <Download className="h-4 w-4" /> Salary Slip PDF
          </button>
        </div>
      </div>

      {/* Minimal Summary Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {summaryItems.map((item) => (
          <div key={item.label} className="bg-white rounded-xl border border-slate-200 p-3.5 shadow-sm">
            <div className="text-[11px] font-semibold text-slate-500 uppercase">{item.label}</div>
            <div className="mt-1 text-base font-bold text-slate-900">{item.value}</div>
          </div>
        ))}
      </div>

      {/* Visual Monthly Calendar */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-base font-bold text-slate-900">Monthly Attendance Calendar</h2>
          <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
            <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800">Present</span>
            <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-800">Absent / Sandwich</span>
            <span className="px-2 py-0.5 rounded bg-blue-100 text-blue-800">Overtime</span>
            <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-700">Weekly Off</span>
            <span className="px-2 py-0.5 rounded bg-purple-100 text-purple-800">Chutti (Full)</span>
            <span className="px-2 py-0.5 rounded bg-orange-100 text-orange-800">Chutti (Half)</span>
          </div>
        </div>

        <div className="grid grid-cols-7 gap-2 text-center text-xs font-semibold text-slate-500 mb-2">
          {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => (
            <div key={d}>{d}</div>
          ))}
        </div>

        <div className="grid grid-cols-7 gap-2">
          {Array.from({ length: firstWeekday }).map((_, i) => (
            <div key={`empty-${i}`} className="h-20 rounded-xl bg-slate-50/50" />
          ))}
          {Array.from({ length: daysInMonth }, (_, i) => {
            const day = i + 1;
            const rec = recByDay[day];
            const st = rec ? STATUS_STYLE[rec.status] || STATUS_STYLE.PRESENT : null;
            const showWorkingHrs = rec && rec.actual_minutes > 0 && ["PRESENT", "LATE", "OVERTIME"].includes(rec.status);
            return (
              <div
                key={day}
                className={`h-20 rounded-xl border p-2 flex flex-col justify-between text-left ${
                  st ? st.bg : "bg-white border-slate-100"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-xs font-bold">{day}</span>
                  {rec && (
                    <span className="text-[10px] font-semibold truncate">
                      {showWorkingHrs ? fmtMins(rec.actual_minutes) : st?.label}
                    </span>
                  )}
                </div>
                {rec && rec.checkin_time && (
                  <div className="text-[10px] leading-tight">
                    <div>In: {fmtTime12(rec.checkin_time)}</div>
                    <div>Out: {fmtTime12(rec.checkout_time)}</div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Detailed Monthly Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200">
          <h2 className="text-base font-bold text-slate-900">Daily Attendance Log</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
              <tr>
                <th className="px-3.5 py-3">Date</th>
                <th className="px-3.5 py-3">Check-in</th>
                <th className="px-3.5 py-3">Check-out</th>
                <th className="px-3.5 py-3">Expected</th>
                <th className="px-3.5 py-3">Actual</th>
                <th className="px-3.5 py-3">Overtime (mins)</th>
                <th className="px-3.5 py-3">Shortfall (mins)</th>
                <th className="px-3.5 py-3">Approved Chutti</th>
                <th className="px-3.5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((r: any) => {
                const st = STATUS_STYLE[r.status] || { bg: "bg-slate-100 text-slate-700", label: r.status };
                return (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td className="px-3.5 py-2.5 font-medium text-slate-900">{r.attendance_date}</td>
                    <td className="px-3.5 py-2.5">{fmtTime12(r.checkin_time)}</td>
                    <td className="px-3.5 py-2.5">{fmtTime12(r.checkout_time)}</td>
                    <td className="px-3.5 py-2.5">{fmtMins(r.expected_minutes)}</td>
                    <td className="px-3.5 py-2.5 font-medium">{fmtMins(r.actual_minutes)}</td>
                    <td className="px-3.5 py-2.5 text-blue-700 font-semibold">{r.overtime_minutes} mins</td>
                    <td className="px-3.5 py-2.5 text-rose-700 font-semibold">{r.shortfall_minutes} mins</td>
                    <td className="px-3.5 py-2.5">
                      {r.approved_chutti === "FULL_TIME"
                        ? "Full Time"
                        : r.approved_chutti === "HALF_TIME"
                        ? "Half Time"
                        : "—"}
                    </td>
                    <td className="px-3.5 py-2.5">
                      <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${st.bg}`}>
                        {st.label}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
