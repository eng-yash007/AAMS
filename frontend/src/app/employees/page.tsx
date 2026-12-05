"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Pencil, Trash2, Calendar, Search, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { fmtHHMM12 } from "@/lib/time";
import { ModalMotion } from "@/components/ui/MotionPrimitives";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

interface Employee {
  id: number;
  biometric_id: string;
  name: string;
  monthly_salary: number;
  daily_duty_hours: number;
  expected_checkin: string;
  expected_checkout: string;
  weekly_off_day: number;
  free_paid_leaves_per_month: number;
  exempt_ot_shortfall: boolean;
  date_of_joining: string;
  status: string;
}

const EMPTY_FORM = {
  biometric_id: "",
  name: "",
  monthly_salary: 18000,
  daily_duty_hours: 8,
  expected_checkin: "10:00",
  expected_checkout: "18:00",
  weekly_off_day: 2,
  free_paid_leaves_per_month: 0,
  exempt_ot_shortfall: false,
  date_of_joining: new Date().toISOString().slice(0, 10),
  status: "Active",
};

export default function EmployeesPage() {
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<Employee | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState("");

  const loadEmployees = () => {
    const qs = search ? `?search=${encodeURIComponent(search)}` : "";
    apiFetch<Employee[]>(`/api/employees${qs}`).then(setEmployees).catch(console.error);
  };

  useEffect(() => {
    loadEmployees();
  }, [search]);

  const openAdd = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setError("");
    setShowModal(true);
  };

  const openEdit = (emp: Employee) => {
    setEditing(emp);
    setForm({
      biometric_id: emp.biometric_id,
      name: emp.name,
      monthly_salary: emp.monthly_salary,
      daily_duty_hours: emp.daily_duty_hours,
      expected_checkin: emp.expected_checkin,
      expected_checkout: emp.expected_checkout,
      weekly_off_day: emp.weekly_off_day,
      free_paid_leaves_per_month: emp.free_paid_leaves_per_month ?? 0,
      exempt_ot_shortfall: emp.exempt_ot_shortfall ?? false,
      date_of_joining: emp.date_of_joining,
      status: emp.status,
    });
    setError("");
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editing) {
        await apiFetch(`/api/employees/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify(form),
        });
      } else {
        await apiFetch("/api/employees", {
          method: "POST",
          body: JSON.stringify(form),
        });
      }
      setShowModal(false);
      loadEmployees();
    } catch (err: any) {
      setError(err.message || "Failed to save staff");
    }
  };

  const handleDelete = async (emp: Employee) => {
    if (!confirm(`Delete staff ${emp.name} (Machine ID: ${emp.biometric_id})?`)) return;
    await apiFetch(`/api/employees/${emp.id}`, { method: "DELETE" });
    loadEmployees();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Staff Management</h1>
          <p className="text-sm text-slate-500">Manage Machine ID, Name, Duty Hours, Shift & Salary</p>
        </div>
        <button
          onClick={openAdd}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold shadow-sm"
        >
          <Plus className="h-4 w-4" /> Add Staff
        </button>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center gap-3">
          <div className="relative flex-1 max-w-sm">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-2.5" />
            <input
              type="text"
              placeholder="Search name or Machine ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Machine ID</th>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Shift & Duty</th>
                <th className="px-4 py-3">Weekly Off</th>
                <th className="px-4 py-3">Free Leaves & Rules</th>
                <th className="px-4 py-3">Monthly Salary</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {employees.map((emp) => (
                <tr key={emp.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3.5 font-semibold text-slate-900">{emp.biometric_id}</td>
                  <td className="px-4 py-3.5">
                    <Link href={`/employees/${emp.id}`} className="font-semibold text-indigo-600 hover:underline">
                      {emp.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-medium text-slate-800">{emp.daily_duty_hours} hrs/day</div>
                    <div className="text-xs text-slate-500">
                      {fmtHHMM12(emp.expected_checkin)} – {fmtHHMM12(emp.expected_checkout)}
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-slate-700">{WEEKDAYS[emp.weekly_off_day]}</td>
                  <td className="px-4 py-3.5 text-xs">
                    <div>{emp.free_paid_leaves_per_month || 0} free leaves/mo</div>
                    {emp.exempt_ot_shortfall && (
                      <span className="inline-block mt-0.5 px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">
                        OT/Shortfall Exempt
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-slate-900">
                    ₹{emp.monthly_salary.toLocaleString("en-IN")}
                  </td>
                  <td className="px-4 py-3.5">
                    <span
                      className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                        emp.status === "Active"
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {emp.status}
                    </span>
                  </td>
                  <td className="px-4 py-3.5 text-right space-x-1">
                    <Link
                      href={`/employees/${emp.id}`}
                      title="Monthly Calendar"
                      className="inline-flex p-2 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50"
                    >
                      <Calendar className="h-4 w-4" />
                    </Link>
                    <button
                      onClick={() => openEdit(emp)}
                      title="Edit"
                      className="inline-flex p-2 rounded-lg text-slate-500 hover:text-amber-600 hover:bg-amber-50"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(emp)}
                      title="Delete"
                      className="inline-flex p-2 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </td>
                </tr>
              ))}
              {employees.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                    No staff found. Click &quot;Add Staff&quot; to get started.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal */}
      <ModalMotion open={showModal} onClose={() => setShowModal(false)}>
        <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-slate-900">
                {editing ? `Edit ${editing.name}` : "Add New Staff"}
              </h2>
              <button onClick={() => setShowModal(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
                {error}
              </div>
            )}

            <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Machine ID *</label>
                <input
                  type="text"
                  value={form.biometric_id}
                  onChange={(e) => setForm({ ...form, biometric_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Staff Name *</label>
                <input
                  type="text"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Monthly Salary (₹)</label>
                <input
                  type="number"
                  value={form.monthly_salary}
                  onChange={(e) => setForm({ ...form, monthly_salary: Number(e.target.value) })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Daily Duty Hours</label>
                <input
                  type="number"
                  step="0.5"
                  value={form.daily_duty_hours}
                  onChange={(e) => setForm({ ...form, daily_duty_hours: Number(e.target.value) })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Expected Check-in</label>
                <input
                  type="time"
                  value={form.expected_checkin}
                  onChange={(e) => setForm({ ...form, expected_checkin: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Expected Check-out</label>
                <input
                  type="time"
                  value={form.expected_checkout}
                  onChange={(e) => setForm({ ...form, expected_checkout: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Weekly Off</label>
                <select
                  value={form.weekly_off_day}
                  onChange={(e) => setForm({ ...form, weekly_off_day: Number(e.target.value) })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                >
                  {WEEKDAYS.map((day, idx) => (
                    <option key={day} value={idx}>
                      {day}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Date of Joining</label>
                <input
                  type="date"
                  value={form.date_of_joining}
                  onChange={(e) => setForm({ ...form, date_of_joining: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Free Paid Leaves / Month</label>
                <input
                  type="number"
                  min={0}
                  max={31}
                  value={form.free_paid_leaves_per_month}
                  onChange={(e) => setForm({ ...form, free_paid_leaves_per_month: Number(e.target.value) })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Status</label>
                <select
                  value={form.status}
                  onChange={(e) => setForm({ ...form, status: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
                >
                  <option value="Active">Active</option>
                  <option value="Inactive">Inactive</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700">
                  <input
                    type="checkbox"
                    checked={form.exempt_ot_shortfall}
                    onChange={(e) => setForm({ ...form, exempt_ot_shortfall: e.target.checked })}
                    className="rounded border-slate-300"
                  />
                  Exempt from Late / Overtime / Shortfall (₹10/10m) system
                </label>
              </div>

              <div className="sm:col-span-2 flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-200 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
                >
                  {editing ? "Save Changes" : "Add Staff"}
                </button>
              </div>
            </form>
      </ModalMotion>
    </div>
  );
}
