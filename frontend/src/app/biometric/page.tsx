"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { UploadCloud, CheckCircle2, AlertCircle, FileSpreadsheet, HardDrive } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { saveActivePeriod } from "@/lib/period";

export default function BiometricImportPage() {
  const [devices, setDevices] = useState<any[]>([]);
  const [selectedDevice, setSelectedDevice] = useState<string>("");
  const [clockMode, setClockMode] = useState<string>("12HR_SHIFT_INFER");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch<any[]>("/api/biometric/devices")
      .then((d) => {
        setDevices(d);
        if (d.length > 0) setSelectedDevice(String(d[0].id));
      })
      .catch(console.error);
  }, []);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    setFile(f);
    setResult(null);
    setError("");
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", f);
      const data = await apiFetch("/api/biometric/preview", { method: "POST", body: fd });
      setPreview(data);
      const initialMap: Record<string, string> = {};
      Object.entries(data.suggested_mapping || {}).forEach(([k, v]) => {
        if (v) initialMap[k] = String(v);
      });
      setMapping(initialMap);
    } catch (err: any) {
      setError(err.message || "Failed to preview file");
    } finally {
      setLoading(false);
    }
  };

  const handleImport = async () => {
    if (!file) return;
    setError("");
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("mapping_json", JSON.stringify(mapping));
      fd.append("clock_mode", clockMode);
      if (selectedDevice) fd.append("device_id", selectedDevice);
      const res = await apiFetch("/api/biometric/import", { method: "POST", body: fd });
      setResult(res);
      if (res.imported_year && res.imported_month) {
        saveActivePeriod(res.imported_year, res.imported_month);
      }
    } catch (err: any) {
      setError(err.message || "Import failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Biometric Data Import (USB / CSV / Excel)</h1>
        <p className="text-sm text-slate-500">
          Upload weekly punch logs extracted from your biometric machine via USB or data cable. Duplicates are automatically skipped.
        </p>
      </div>

      {/* Connected Device Info */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center gap-3 mb-3">
          <div className="h-9 w-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center">
            <HardDrive className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-900">Biometric Machine Source</h2>
            <p className="text-xs text-slate-500">First-In, Last-Out calculation · Auto-matches Biometric IDs to Employees</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <select
            value={selectedDevice}
            onChange={(e) => setSelectedDevice(e.target.value)}
            className="flex-1 min-w-[240px] max-w-md px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            {devices.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.brand} — {d.connection_type})
              </option>
            ))}
          </select>
          <select
            value={clockMode}
            onChange={(e) => setClockMode(e.target.value)}
            className="flex-1 min-w-[240px] max-w-md px-3 py-2 rounded-xl border border-slate-200 text-sm bg-white"
          >
            <option value="12HR_SHIFT_INFER">12-Hour Machine Clock (Smart AM/PM detection)</option>
            <option value="AUTO">24-Hour / Explicit AM-PM in File</option>
          </select>
        </div>
      </div>

      {/* Upload Box */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-2xl p-8 cursor-pointer hover:border-indigo-400 hover:bg-indigo-50/30 transition-colors">
          <UploadCloud className="h-10 w-10 text-indigo-500 mb-3" />
          <span className="text-sm font-semibold text-slate-800">
            {file ? file.name : "Click to upload Biometric CSV, TXT, or Excel (.csv, .txt, .xlsx, .xls)"}
          </span>
          <span className="text-xs text-slate-500 mt-1">
            Supports punch-log format (Biometric ID + Punch Time) or daily Check-in / Check-out format
          </span>
          <input type="file" accept=".csv,.txt,.dat,.xlsx,.xls" onChange={handleFileChange} className="hidden" />
        </label>

        {error && (
          <div className="mt-4 p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        {result && (
          <div className="mt-5 p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900 space-y-2">
            <div className="flex items-center gap-2 font-semibold text-sm">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              Import Complete (Batch: {result.batch_id})
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs pt-1">
              <div className="bg-white/80 p-2.5 rounded-lg">
                <div className="text-slate-500">Inserted Punches</div>
                <div className="text-base font-bold text-emerald-700">{result.inserted_punches}</div>
              </div>
              <div className="bg-white/80 p-2.5 rounded-lg">
                <div className="text-slate-500">Duplicates Skipped</div>
                <div className="text-base font-bold text-slate-700">{result.duplicates_skipped}</div>
              </div>
              <div className="bg-white/80 p-2.5 rounded-lg">
                <div className="text-slate-500">Employees Updated</div>
                <div className="text-base font-bold text-indigo-700">{result.employees_recalculated}</div>
              </div>
              <div className="bg-white/80 p-2.5 rounded-lg">
                <div className="text-slate-500">Invalid Rows</div>
                <div className="text-base font-bold text-amber-700">{result.invalid_rows}</div>
              </div>
            </div>
            {result.date_min && (
              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-emerald-200/70 text-xs">
                <span>
                  Imported Dates: <strong>{result.date_min}</strong> to <strong>{result.date_max}</strong>
                </span>
                <div className="flex gap-2">
                  <Link href="/" className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700">
                    Open Dashboard
                  </Link>
                  <Link href="/attendance" className="px-3 py-1 rounded-lg bg-white border border-emerald-300 text-emerald-800 font-semibold hover:bg-emerald-100">
                    View Attendance
                  </Link>
                  <Link href="/payroll" className="px-3 py-1 rounded-lg bg-white border border-emerald-300 text-emerald-800 font-semibold hover:bg-emerald-100">
                    Calculate Payroll
                  </Link>
                </div>
              </div>
            )}
            {result.auto_created_staff?.length > 0 && (
              <div className="text-xs text-indigo-800 bg-indigo-50 border border-indigo-200 p-2.5 rounded-lg">
                Auto-created new staff (please set their salary in Employees):{" "}
                <strong>{result.auto_created_staff.join(", ")}</strong>
              </div>
            )}
            {result.unmapped_biometric_ids?.length > 0 && (
              <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 p-2.5 rounded-lg">
                Unmapped Biometric IDs (not found in Employees):{" "}
                <strong>{result.unmapped_biometric_ids.join(", ")}</strong>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Column Mapping & Preview */}
      {preview && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex items-center gap-2">
              <FileSpreadsheet className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-bold text-slate-900">
                Column Mapping & Preview ({preview.total_rows} rows)
              </h2>
            </div>
            <button
              onClick={handleImport}
              disabled={loading}
              className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-60"
            >
              {loading ? "Processing..." : "Confirm & Import Punches"}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-4 gap-3">
            {[
              { key: "biometric_id", label: "Biometric / Emp ID *" },
              { key: "timestamp", label: "Punch Timestamp" },
              { key: "date", label: "Date (if separate)" },
              { key: "time", label: "Time (if separate)" },
              { key: "checkin", label: "Check-In (daily format)" },
              { key: "checkout", label: "Check-Out (daily format)" },
              { key: "punch_type", label: "Punch Type (IN/OUT)" },
            ].map((field) => (
              <div key={field.key}>
                <label className="block text-xs font-semibold text-slate-600 mb-1">{field.label}</label>
                <select
                  value={mapping[field.key] || ""}
                  onChange={(e) => setMapping({ ...mapping, [field.key]: e.target.value })}
                  className="w-full px-3 py-1.5 rounded-lg border border-slate-200 text-xs bg-white"
                >
                  <option value="">-- Not mapped --</option>
                  {preview.columns.map((col: string) => (
                    <option key={col} value={col}>
                      {col}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>

          <div className="overflow-x-auto border border-slate-200 rounded-xl">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  {preview.columns.map((col: string) => (
                    <th key={col} className="px-3 py-2">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {preview.preview_rows.map((row: any, idx: number) => (
                  <tr key={idx}>
                    {preview.columns.map((col: string) => (
                      <td key={col} className="px-3 py-2 text-slate-700 whitespace-nowrap">
                        {row[col]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
