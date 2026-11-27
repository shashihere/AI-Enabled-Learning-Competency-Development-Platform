import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardCheck, Download } from "lucide-react";
import api from "../../services/api";

export default function CompetenciesPage() {
  const navigate = useNavigate();
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.get("competencies/gaps/"), api.get("competencies/progress/")])
      .then(([gapRes, progRes]) => {
        setReport(gapRes.data);
        setHistory(progRes.data || []);
      })
      .finally(() => setLoading(false));
  }, []);

  const handleStartBaseline = async () => {
    try {
      const res = await api.post("competencies/baseline/");
      navigate(`/assessments/${res.data.assessment_id}/take`);
    } catch (err) {
      alert(err.response?.data?.detail || "Could not start baseline assessment.");
    }
  };

  const handleDownloadCsv = async () => {
    const res = await api.get("analytics/reports/?type=employee&export=csv", { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "competency_gap_report.csv");
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading competency profile...</div>;

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">
            Competency Gap Analysis — {report?.designation}
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Overall Score: <span className="font-bold text-[#0f2942]">{report?.overall_score}%</span> &middot;{" "}
            Skills Below Target: <span className="font-bold text-amber-700">{report?.skills_below_target}</span>
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={handleDownloadCsv}
            className="px-3.5 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5"
          >
            <Download size={16} /> Export CSV
          </button>
          <button
            onClick={handleStartBaseline}
            className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-sm font-medium inline-flex items-center gap-1.5"
          >
            <ClipboardCheck size={16} /> Re-Assess Baseline
          </button>
        </div>
      </div>

      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Competency</th>
                <th className="px-5 py-3">Category</th>
                <th className="px-5 py-3">Score</th>
                <th className="px-5 py-3">Current</th>
                <th className="px-5 py-3">Required</th>
                <th className="px-5 py-3">Gap</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(report?.competencies || []).map((c) => (
                <tr key={c.competency_id} className="hover:bg-slate-50">
                  <td className="px-5 py-3.5 font-semibold text-slate-800">{c.competency_name}</td>
                  <td className="px-5 py-3.5 text-slate-600">{c.category_name}</td>
                  <td className="px-5 py-3.5 font-medium">{c.score}%</td>
                  <td className="px-5 py-3.5">Level {c.current_level}</td>
                  <td className="px-5 py-3.5">Level {c.required_level}</td>
                  <td className="px-5 py-3.5 font-bold text-amber-700">{c.gap}</td>
                  <td className="px-5 py-3.5">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                        c.gap === 0 ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {c.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {history.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3">Assessment Competency History</h2>
          <div className="space-y-2">
            {history.slice(0, 8).map((h) => (
              <div key={h.id} className="flex items-center justify-between text-xs py-2 border-b border-slate-100 last:border-0">
                <div>
                  <span className="font-semibold text-slate-800">{h.competency_name}</span>{" "}
                  <span className="text-slate-400">({h.source})</span>
                </div>
                <div className="font-medium text-slate-700">
                  Level {h.level} &middot; {h.score}%
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
