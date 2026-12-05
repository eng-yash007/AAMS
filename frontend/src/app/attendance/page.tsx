"use client";

import React, { useEffect, useState } from "react";
import { Edit3, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useActivePeriod } from "@/lib/period";
import { fmtTime12 } from "@/lib/time";

function fmtMins(m: number) {
  if (!m) return "0m";
  const h = Math.floor(m / 60);
  const rem = m % 60;
  return h > 0 ? `${h}h ${rem}m` : `${rem}m`;
}

export default function AttendancePage() {
  const { year, month, setYear, setMonth, ready } = useActivePeriod();
  const [records, setRecords] = useState<any[]>([]);
  const [employees, setEmployees] = useState<any[]>([]);
  const [filterEmp, setFilterEmp] = useState("");
  const [filterStatus, setFilterStatus] = useState("");

  // Correction & Approved Chutti modal
  const [editingRec, setEditingRec] = useState<any>(null);
  const [corrIn, setCorrIn] = useState("");
  const [corrOut, setCorrOut] = useState("");
  const [corrChutti, setCorrChutti] = useState("NONE");
  const [corrStatus, setCorrStatus] = useState("");
  const [corrReason, setCorrReason] = useState("");

  const loadAll = () => {
    const qs = new URLSearchParams({ year: String(year), month: String(month) });
    if (filterEmp) qs.set("employee_id", filterEmp);
    if (filterStatus) qs.set("status", filterStatus);

    apiFetch<any[]>(`/api/attendance?${qs.toString()}`).then(setRecords).catch(console.error);
    apiFetch<any[]>("/api/employees").then(setEmployees).catch(console.error);
  };

  useEffect(() => {
    if (!ready) return;
    loadAll();
  }, [year, month, filterEmp, filterStatus, ready]);

  const handleRecalculate = async () => {
    await apiFetch(`/api/attendance/recalculate?year=${year}&month=${month}`, { method: "POST" });
    loadAll();
  };

  const openCorrection = (rec: any) => {
    setEditingRec(rec);
    setCorrIn(rec.checkin_time ? rec.checkin_time.slice(0, 16) : `${rec.attendance_date}T10:00`);
    setCorrOut(rec.checkout_time ? rec.checkout_time.slice(0, 16) : `${rec.attendance_date}T18:00`);
    setCorrChutti(rec.approved_chutti || "NONE");
    setCorrStatus("");
    setCorrReason("");
  };

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch(`/api/attendance/${editingRec.id}/correct`, {
      method: "PUT",
      body: JSON.stringify({
        new_checkin: corrIn ? `${corrIn}:00` : null,
        new_checkout: corrOut ? `${corrOut}:00` : null,
        new_status: corrStatus || null,
        approved_chutti: corrChutti,
        reason: corrReason,
      }),
    });
    setEditingRec(null);
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Attendance Logs & Approved Chutti</h1>
          <p className="text-sm text-slate-500">
            Overtime = extra mins beyond duty (+₹10/10m) · Shortfall = missing mins below duty (-₹10/10m) · Approved Chutti (Full/Half)
          </p>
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
            onClick={handleRecalculate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-sm font-semibold text-slate-700"
          >
            <RefreshCw className="h-4 w-4" /> Recalculate
          </button>
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex flex-wrap gap-3">
          <select
            value={filterEmp}
            onChange={(e) => setFilterEmp(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            <option value="">All Staff</option>
            {employees.map((e) => (
              <option key={e.id} value={e.id}>
                {e.name} (Machine ID: {e.biometric_id})
              </option>
            ))}
          </select>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            <option value="">All Statuses</option>
            {["PRESENT", "OVERTIME", "LATE", "ABSENT", "SANDWICH_ABSENT", "WEEKLY_OFF", "CHUTTI_FULL", "CHUTTI_HALF", "MISSING_PUNCH"].map(
              (s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              )
            )}
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 font-semibold uppercase border-b border-slate-200">
              <tr>
                <th className="px-3.5 py-3">Date</th>
                <th className="px-3.5 py-3">Staff</th>
                <th className="px-3.5 py-3">In</th>
                <th className="px-3.5 py-3">Out</th>
                <th className="px-3.5 py-3">Actual / Exp</th>
                <th className="px-3.5 py-3">Overtime (mins)</th>
                <th className="px-3.5 py-3">Shortfall (mins)</th>
                <th className="px-3.5 py-3">Approved Chutti</th>
                <th className="px-3.5 py-3">Status</th>
                <th className="px-3.5 py-3 text-right">Edit / Chutti</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {records.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/70">
                  <td className="px-3.5 py-2.5 font-medium">{r.attendance_date}</td>
                  <td className="px-3.5 py-2.5 font-semibold text-slate-900">{r.employee_name}</td>
                  <td className="px-3.5 py-2.5">{fmtTime12(r.checkin_time)}</td>
                  <td className="px-3.5 py-2.5">{fmtTime12(r.checkout_time)}</td>
                  <td className="px-3.5 py-2.5">
                    {fmtMins(r.actual_minutes)} / {fmtMins(r.expected_minutes)}
                  </td>
                  <td className="px-3.5 py-2.5 text-blue-600 font-semibold">{r.overtime_minutes} mins</td>
                  <td className="px-3.5 py-2.5 text-rose-600 font-semibold">{r.shortfall_minutes} mins</td>
                  <td className="px-3.5 py-2.5">
                    {r.approved_chutti === "FULL_TIME" ? (
                      <span className="px-2 py-0.5 rounded-full bg-purple-100 text-purple-800 font-semibold">Full Time</span>
                    ) : r.approved_chutti === "HALF_TIME" ? (
                      <span className="px-2 py-0.5 rounded-full bg-orange-100 text-orange-800 font-semibold">Half Time</span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-3.5 py-2.5">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                        r.status === "SANDWICH_ABSENT" || r.status === "ABSENT"
                          ? "bg-rose-100 text-rose-800"
                          : r.status === "WEEKLY_OFF"
                          ? "bg-slate-200 text-slate-700"
                          : r.status === "OVERTIME"
                          ? "bg-blue-100 text-blue-800"
                          : r.status === "CHUTTI_FULL"
                          ? "bg-purple-100 text-purple-800"
                          : r.status === "CHUTTI_HALF"
                          ? "bg-orange-100 text-orange-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="px-3.5 py-2.5 text-right">
                    <button
                      onClick={() => openCorrection(r)}
                      title="Edit Punch or Approve Chutti"
                      className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Correction & Approved Chutti Modal */}
      {editingRec && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-xl w-full max-w-md p-6">
            <h2 className="text-lg font-bold text-slate-900 mb-1">
              Edit / Approved Chutti — {editingRec.employee_name}
            </h2>
            <p className="text-xs text-slate-500 mb-4">Date: {editingRec.attendance_date}</p>
            <form onSubmit={submitCorrection} className="space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Approved Chutti (Permission)</label>
                <select
                  value={corrChutti}
                  onChange={(e) => setCorrChutti(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
                >
                  <option value="NONE">Normal Attendance (No Chutti)</option>
                  <option value="FULL_TIME">Full Time (Full Day Paid)</option>
                  <option value="HALF_TIME">Half Time (Half Day Paid)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Check-in</label>
                <input
                  type="datetime-local"
                  value={corrIn}
                  onChange={(e) => setCorrIn(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Check-out</label>
                <input
                  type="datetime-local"
                  value={corrOut}
                  onChange={(e) => setCorrOut(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason *</label>
                <input
                  type="text"
                  value={corrReason}
                  onChange={(e) => setCorrReason(e.target.value)}
                  placeholder="e.g. Staff left early with permission"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setEditingRec(null)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold"
                >
                  Save & Recalculate
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
