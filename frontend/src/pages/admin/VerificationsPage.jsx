import { useEffect, useState } from "react";
import { Check, ExternalLink, FileCheck2, RefreshCw, Upload, X } from "lucide-react";
import api from "../../services/api";

const SAMPLE_SYNC_JSON = JSON.stringify(
  [
    {
      username: "employee",
      course_id: "IGOT-PY-202",
      certificate_id: "IGOT-CERT-2026-0091",
    },
  ],
  null,
  2
);

export default function VerificationsPage() {
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState("pending_verification");
  const [rejectNotes, setRejectNotes] = useState({});
  const [syncStatus, setSyncStatus] = useState(null);
  const [jsonInput, setJsonInput] = useState(SAMPLE_SYNC_JSON);
  const [syncResult, setSyncResult] = useState("");
  const [syncing, setSyncing] = useState(false);

  const loadAll = () => {
    Promise.all([
      api.get("learning/verifications/", { params: statusFilter ? { status: statusFilter } : {} }),
      api.get("learning/igot/sync/"),
    ]).then(([vRes, sRes]) => {
      setItems(vRes.data || []);
      setSyncStatus(sRes.data || null);
    });
  };

  useEffect(() => {
    loadAll();
  }, [statusFilter]);

  const handleApprove = async (id) => {
    await api.post(`learning/verifications/${id}/approve/`);
    loadAll();
  };

  const handleReject = async (id) => {
    const note = (rejectNotes[id] || "Certificate proof could not be verified.").trim();
    await api.post(`learning/verifications/${id}/reject/`, { verification_notes: note });
    loadAll();
  };

  const handleOfficialSync = async () => {
    setSyncing(true);
    setSyncResult("");
    try {
      const res = await api.post("learning/igot/sync/");
      setSyncResult(res.data?.detail || "Sync completed.");
      loadAll();
    } catch (err) {
      setSyncResult(err.response?.data?.detail || "Sync failed.");
    } finally {
      setSyncing(false);
    }
  };

  const handleImportJson = async (e) => {
    e.preventDefault();
    setSyncResult("");
    try {
      const parsed = JSON.parse(jsonInput);
      const res = await api.post("learning/igot/sync/", { records: parsed });
      setSyncResult(
        `${res.data?.detail} (Unmatched: ${res.data?.unmatched?.length || 0})`
      );
      loadAll();
    } catch (err) {
      setSyncResult(err.response?.data?.detail || "Invalid JSON array or import error.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Certificate Verification Queue */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-[#0f2942] flex items-center gap-2">
              <FileCheck2 size={21} className="text-emerald-700" /> Certificate Verification &amp; iGOT API Sync
            </h1>
            <p className="text-sm text-slate-600 mt-1">
              Review employee-uploaded completion certificates or synchronize completion records from iGOT Karmayogi.
            </p>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="pending_verification">Pending Verification</option>
            <option value="verified">Verified</option>
            <option value="rejected">Rejected</option>
            <option value="">All Submissions</option>
          </select>
        </div>

        {items.length === 0 ? (
          <div className="text-sm text-slate-500 py-6 text-center border border-dashed border-slate-200 rounded-lg">
            No submissions in this status.
          </div>
        ) : (
          <div className="space-y-3">
            {items.map((item) => (
              <div key={item.id} className="p-4 rounded-lg border border-slate-200 bg-slate-50 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-bold text-sm text-[#0f2942]">{item.employee_name}</span>
                      <span className="text-xs text-slate-500">(@{item.employee_username})</span>
                      <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded bg-white border border-slate-200">
                        {item.completion_status.replace("_", " ")}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-slate-800 mt-1">{item.course_title}</div>
                    <div className="text-xs text-slate-600 mt-0.5">
                      {item.provider} &middot; Certificate ID:{" "}
                      <span className="font-mono font-semibold">{item.certificate_id || "None"}</span>
                    </div>
                  </div>

                  {item.certificate_file && (
                    <a
                      href={item.certificate_file}
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-1.5 rounded-lg border border-[#0f2942] text-[#0f2942] text-xs font-semibold inline-flex items-center gap-1.5 hover:bg-white shrink-0"
                    >
                      View Certificate <ExternalLink size={13} />
                    </a>
                  )}
                </div>

                {item.extracted_certificate_text && (
                  <div className="text-[11px] bg-white border border-slate-200 rounded p-2.5 text-slate-600 font-mono whitespace-pre-wrap max-h-28 overflow-y-auto">
                    {item.extracted_certificate_text}
                  </div>
                )}

                {item.completion_status === "pending_verification" && (
                  <div className="flex flex-col sm:flex-row gap-2 pt-2 border-t border-slate-200">
                    <input
                      value={rejectNotes[item.id] || ""}
                      onChange={(e) => setRejectNotes({ ...rejectNotes, [item.id]: e.target.value })}
                      placeholder="Verification or rejection note (optional)..."
                      className="flex-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
                    />
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleApprove(item.id)}
                        className="px-3.5 py-1.5 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold inline-flex items-center gap-1"
                      >
                        <Check size={14} /> Approve
                      </button>
                      <button
                        onClick={() => handleReject(item.id)}
                        className="px-3.5 py-1.5 rounded-lg bg-red-600 hover:bg-red-700 text-white text-xs font-semibold inline-flex items-center gap-1"
                      >
                        <X size={14} /> Reject
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* iGOT Karmayogi API Sync Adapter */}
      <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-[#0f2942]">iGOT Karmayogi Completion Sync Adapter</h2>
            <p className="text-xs text-slate-600 mt-0.5">{syncStatus?.message}</p>
          </div>
          <button
            onClick={handleOfficialSync}
            disabled={syncing}
            className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-xs font-semibold inline-flex items-center gap-1.5"
          >
            <RefreshCw size={14} className={syncing ? "animate-spin" : ""} />
            {syncing ? "Syncing..." : "Poll Official iGOT API"}
          </button>
        </div>

        <form onSubmit={handleImportJson} className="space-y-2.5 pt-3 border-t border-slate-100">
          <div className="text-xs font-semibold text-slate-700">
            Batch Import / Test Completion Sync JSON (for offline or pilot sync testing)
          </div>
          <textarea
            rows={5}
            value={jsonInput}
            onChange={(e) => setJsonInput(e.target.value)}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 font-mono text-xs bg-slate-50"
          />
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold inline-flex items-center gap-1.5"
          >
            <Upload size={14} /> Import &amp; Verify Completions
          </button>
        </form>

        {syncResult && (
          <div className="p-3 rounded-lg bg-slate-100 border border-slate-200 text-xs text-slate-800">
            {syncResult}
          </div>
        )}
      </div>
    </div>
  );
}
