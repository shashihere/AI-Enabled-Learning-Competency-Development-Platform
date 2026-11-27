import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  FileCheck2,
  PlayCircle,
  RefreshCw,
  Sparkles,
  Upload,
  XCircle,
} from "lucide-react";
import api from "../../services/api";

export default function RecommendationsPage() {
  const [recs, setRecs] = useState([]);
  const [paths, setPaths] = useState([]);
  const [enrollments, setEnrollments] = useState([]);
  const [igotStatus, setIgotStatus] = useState(null);
  const [syncMessage, setSyncMessage] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [showArchived, setShowArchived] = useState(false);

  // Proof submission state keyed by item id
  const [openProofItemId, setOpenProofItemId] = useState(null);
  const [certFiles, setCertFiles] = useState({});
  const [certIds, setCertIds] = useState({});
  const [certNotes, setCertNotes] = useState({});
  const [submittingId, setSubmittingId] = useState(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [recRes, pathRes, enrRes, syncRes] = await Promise.all([
        api.get("learning/recommendations/"),
        api.get("learning/paths/"),
        api.get("learning/enroll/"),
        api.get("learning/igot/sync/"),
      ]);
      setRecs(recRes.data?.recommendations || []);
      setPaths(pathRes.data || []);
      setEnrollments(enrRes.data || []);
      setIgotStatus(syncRes.data || null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleGeneratePath = async () => {
    setGenerating(true);
    try {
      await api.post("learning/paths/generate/");
      await loadData();
    } finally {
      setGenerating(false);
    }
  };

  const handleSyncIGOT = async () => {
    setSyncing(true);
    setSyncMessage("");
    try {
      const res = await api.post("learning/igot/sync/");
      setSyncMessage(res.data?.detail || "Sync check completed.");
      await loadData();
    } catch (err) {
      setSyncMessage(err.response?.data?.detail || "iGOT sync failed.");
    } finally {
      setSyncing(false);
    }
  };

  const handleSubmitProof = async (pathId, itemId) => {
    const file = certFiles[itemId];
    const certId = (certIds[itemId] || "").trim();
    const notes = (certNotes[itemId] || "").trim();
    if (!file && !certId) {
      alert("Please upload a certificate file (PDF/PNG/JPG) or enter a Certificate ID.");
      return;
    }

    setSubmittingId(itemId);
    try {
      const fd = new FormData();
      fd.append("item_id", itemId);
      if (file) fd.append("certificate_file", file);
      if (certId) fd.append("certificate_id", certId);
      if (notes) fd.append("verification_notes", notes);
      await api.post(`learning/paths/${pathId}/submit-proof/`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setOpenProofItemId(null);
      await loadData();
    } catch (err) {
      alert(err.response?.data?.detail || "Failed to submit certificate proof.");
    } finally {
      setSubmittingId(null);
    }
  };

  const handleEnroll = async (rec) => {
    await api.post("learning/enroll/", {
      course_id: rec.course_id,
      igot_course_id: rec.igot_course_id,
    });
    await loadData();
  };

  const handleCompleteEnrollment = async (enrollmentId) => {
    await api.patch("learning/enroll/", { enrollment_id: enrollmentId, progress_percent: 100 });
    await loadData();
  };

  if (loading) return <div className="p-6 text-sm text-slate-500">Computing personalized recommendations...</div>;

  const statusBadge = (status) => {
    if (status === "verified") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
          <CheckCircle2 size={13} /> Verified
        </span>
      );
    }
    if (status === "pending_verification") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
          <Clock size={13} /> Pending Admin Verification
        </span>
      );
    }
    if (status === "rejected") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-100 text-red-800">
          <XCircle size={13} /> Proof Rejected
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-200 text-slate-700">
        Not Verified
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">Personalized Learning &amp; Paths</h1>
          <p className="text-sm text-slate-600 mt-1">
            Courses ranked from your competency gaps. Upload completion certificates for Admin verification or sync via iGOT API.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleSyncIGOT}
            disabled={syncing}
            className="px-3.5 py-2 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50 text-xs font-semibold inline-flex items-center gap-1.5"
            title={igotStatus?.message}
          >
            <RefreshCw size={14} className={syncing ? "animate-spin" : ""} />
            {syncing ? "Syncing..." : "Sync iGOT API"}
          </button>
          <button
            onClick={handleGeneratePath}
            disabled={generating}
            className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-medium inline-flex items-center gap-2"
          >
            <Sparkles size={16} />
            {generating ? "Generating Path..." : "Generate Personalized Path"}
          </button>
        </div>
      </div>

      {syncMessage && (
        <div className="p-3.5 rounded-xl bg-slate-100 border border-slate-200 text-xs text-slate-800">
          <strong>iGOT Sync Status:</strong> {syncMessage}
        </div>
      )}

      {/* Active Learning Paths with Certificate Proof Verification */}
      {paths.length > 0 && (() => {
        const currentPaths = paths.filter((p) => p.status !== "archived");
        const archivedPaths = paths.filter((p) => p.status === "archived");
        const displayedPaths = showArchived ? [...currentPaths, ...archivedPaths] : currentPaths;

        return (
          <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-[#0f2942]">My Learning Paths</h2>
              {archivedPaths.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowArchived(!showArchived)}
                  className="text-xs font-semibold text-slate-600 hover:text-[#0f2942] underline"
                >
                  {showArchived
                    ? "Hide Archived Paths"
                    : `Show Archived Paths (${archivedPaths.length})`}
                </button>
              )}
            </div>

            {displayedPaths.map((p) => {
              const isArchived = p.status === "archived";
              return (
                <div
                  key={p.id}
                  className={`border border-slate-200 rounded-lg p-4 space-y-3 ${
                    isArchived ? "bg-slate-50/70 opacity-80" : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <h3 className="font-semibold text-slate-800 text-sm">{p.title}</h3>
                      <p className="text-xs text-slate-500">{p.description}</p>
                    </div>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-semibold uppercase ${
                        isArchived
                          ? "bg-slate-200 text-slate-700"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {p.status}
                    </span>
                  </div>

                  <div className="space-y-2.5">
                    {p.items.map((item) => {
                      const isOpen = openProofItemId === item.id;
                      const canSubmit =
                        !isArchived &&
                        (item.completion_status === "not_started" || item.completion_status === "rejected");

                  return (
                    <div key={item.id} className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-2.5">
                      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                        <div>
                          <span className="font-semibold text-[#0f2942] mr-2">#{item.priority_order}</span>
                          <span
                            className={
                              item.is_completed ? "line-through text-slate-400 text-sm" : "text-slate-800 font-medium text-sm"
                            }
                          >
                            {item.course_title}
                          </span>
                          <span className="ml-2 text-xs text-slate-500">
                            ({item.provider} &middot; {item.duration_hours}h)
                          </span>
                        </div>

                        <div className="flex items-center gap-2 flex-wrap">
                          {statusBadge(item.completion_status)}
                          {canSubmit && (
                            <button
                              onClick={() => setOpenProofItemId(isOpen ? null : item.id)}
                              className="text-xs px-3 py-1 rounded bg-[#0f2942] text-white hover:bg-[#183b5c] inline-flex items-center gap-1"
                            >
                              <Upload size={13} /> {item.completion_status === "rejected" ? "Re-upload Proof" : "Upload Certificate"}
                            </button>
                          )}
                        </div>
                      </div>

                      {item.completion_status === "rejected" && item.verification_notes && (
                        <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded p-2">
                          <strong>Admin Note:</strong> {item.verification_notes}
                        </div>
                      )}

                      {item.completion_status === "pending_verification" && (
                        <div className="text-xs text-slate-600 flex items-center gap-2">
                          <FileCheck2 size={14} className="text-amber-700" />
                          <span>
                            Proof submitted{item.certificate_id ? ` (Certificate ID: ${item.certificate_id})` : ""}. Awaiting Admin approval.
                          </span>
                        </div>
                      )}

                      {item.completion_status === "verified" && (
                        <div className="text-xs text-emerald-700 flex items-center gap-2">
                          <FileCheck2 size={14} />
                          <span>
                            Verified via {item.verification_source?.replace("_", " ")}
                            {item.certificate_id ? ` · ID: ${item.certificate_id}` : ""}
                          </span>
                        </div>
                      )}

                      {isOpen && (
                        <div className="pt-2 border-t border-slate-200 grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-end">
                          <div>
                            <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                              Certificate File (PDF / PNG / JPG)
                            </label>
                            <input
                              type="file"
                              accept=".pdf,.png,.jpg,.jpeg"
                              onChange={(e) =>
                                setCertFiles({ ...certFiles, [item.id]: e.target.files?.[0] || null })
                              }
                              className="w-full text-xs text-slate-600 file:mr-2 file:py-1 file:px-2.5 file:rounded file:border-0 file:bg-slate-200 file:text-slate-800"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-semibold text-slate-700 mb-1">
                              Certificate ID (or iGOT Ref)
                            </label>
                            <input
                              value={certIds[item.id] || ""}
                              onChange={(e) => setCertIds({ ...certIds, [item.id]: e.target.value })}
                              placeholder="e.g. IGOT-2026-88421"
                              className="w-full px-2.5 py-1.5 rounded border border-slate-300 text-xs bg-white"
                            />
                          </div>
                          <div className="flex gap-2">
                            <input
                              value={certNotes[item.id] || ""}
                              onChange={(e) => setCertNotes({ ...certNotes, [item.id]: e.target.value })}
                              placeholder="Notes (optional)"
                              className="flex-1 px-2.5 py-1.5 rounded border border-slate-300 text-xs bg-white"
                            />
                            <button
                              type="button"
                              disabled={submittingId === item.id}
                              onClick={() => handleSubmitProof(p.id, item.id)}
                              className="px-3 py-1.5 rounded bg-emerald-700 text-white text-xs font-semibold shrink-0 disabled:opacity-50"
                            >
                              {submittingId === item.id ? "Uploading..." : "Submit"}
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
                  </div>
                </div>
              );
            })}
          </div>
        );
      })()}

      {/* Enrollments */}
      {enrollments.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3">My Active &amp; Completed Enrollments</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {enrollments.map((enr) => (
              <div key={enr.id} className="p-3.5 rounded-lg border border-slate-200 flex items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-sm text-slate-800">{enr.title}</div>
                  <div className="text-xs text-slate-500">
                    {enr.provider} &middot; {enr.progress_percent}% &middot; {enr.status}
                    {enr.verification_status === "verified" ? ` · Verified (${enr.sync_source})` : ""}
                  </div>
                </div>
                {enr.status !== "completed" ? (
                  <button
                    onClick={() => handleCompleteEnrollment(enr.id)}
                    className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white text-xs font-medium shrink-0"
                  >
                    Mark Completed
                  </button>
                ) : (
                  <span className="text-xs font-semibold text-emerald-700">Done</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Ranked Recommendations */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {recs.map((rec, i) => (
          <div key={i} className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold px-2.5 py-0.5 rounded bg-[#0f2942] text-white">
                  Relevance {rec.recommendation_score}%
                </span>
                <span className="text-xs font-semibold px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                  {rec.source_type === "igot" ? "iGOT Karmayogi (Sample)" : rec.provider}
                </span>
              </div>
              <h3 className="font-bold text-slate-900">{rec.title}</h3>
              <p className="text-xs text-slate-600 mt-1 line-clamp-2">{rec.description}</p>
              <div className="text-xs text-slate-500 mt-2">
                Target: <span className="font-semibold text-slate-700">{rec.competency_name}</span> &middot;{" "}
                {rec.difficulty} &middot; {rec.duration_hours} hrs
              </div>
            </div>
            <div className="flex items-center justify-between pt-3 border-t border-slate-100">
              <button
                onClick={() => handleEnroll(rec)}
                disabled={rec.is_enrolled}
                className="px-3.5 py-1.5 rounded-lg bg-[#0f2942] text-white text-xs font-semibold inline-flex items-center gap-1.5 disabled:opacity-50"
              >
                <PlayCircle size={14} />
                {rec.already_completed ? "Completed" : rec.is_enrolled ? "Enrolled" : "Enroll"}
              </button>
              {rec.course_url && (
                <a
                  href={rec.course_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-semibold text-emerald-700 inline-flex items-center gap-1 hover:underline"
                >
                  Open Resource <ExternalLink size={13} />
                </a>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
