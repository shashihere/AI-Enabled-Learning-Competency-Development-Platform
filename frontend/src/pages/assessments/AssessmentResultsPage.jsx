import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, XCircle } from "lucide-react";
import api from "../../services/api";

export default function AssessmentResultsPage() {
  const { id } = useParams();
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get(`assessments/${id}/results/`)
      .then((res) => setAttempts(res.data || []))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading results...</div>;
  const latest = attempts[0];

  if (!latest) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-6 text-sm text-slate-600">
        No submitted attempts yet for this assessment.{" "}
        <Link to="/assessments" className="text-emerald-700 font-semibold hover:underline">
          Back to Assessments
        </Link>
      </div>
    );
  }

  const breakdown = Object.values(latest.competency_breakdown || {});

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex items-center justify-between flex-wrap gap-4">
        <div>
          <Link to="/assessments" className="text-xs font-semibold text-slate-500 inline-flex items-center gap-1 mb-2 hover:text-[#0f2942]">
            <ArrowLeft size={14} /> Back to Assessments
          </Link>
          <h1 className="text-xl font-bold text-[#0f2942]">{latest.assessment_title} — Results</h1>
          <p className="text-sm text-slate-600 mt-1">
            Score: <span className="font-bold text-[#0f2942]">{latest.percentage}%</span> ({latest.marks_obtained} /{" "}
            {latest.total_marks} marks)
          </p>
        </div>
        <Link
          to="/competencies"
          className="px-4 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-medium"
        >
          View Updated Competency Gaps
        </Link>
      </div>

      {breakdown.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3">Competency-Wise Performance</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {breakdown.map((b) => (
              <div key={b.competency_id} className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
                <div className="font-semibold text-sm text-slate-800">{b.competency_name}</div>
                <div className="text-xs text-slate-600 mt-1">
                  {b.correct}/{b.total} correct &middot; <span className="font-bold">{b.score}%</span> (Level {b.level})
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <h2 className="text-sm font-bold text-[#0f2942]">Answer Key &amp; Detailed Explanations</h2>
        {(latest.answers || []).map((ans, idx) => (
          <div key={ans.id} className="p-4 rounded-lg border border-slate-200 space-y-2">
            <div className="flex items-start justify-between gap-3">
              <div className="font-semibold text-sm text-slate-900">
                {idx + 1}. {ans.question_text}
              </div>
              {ans.is_correct ? (
                <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700 shrink-0">
                  <CheckCircle2 size={16} /> Correct
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-bold text-red-600 shrink-0">
                  <XCircle size={16} /> Incorrect
                </span>
              )}
            </div>
            <div className="text-xs text-slate-600">
              Your answer: <span className="font-semibold">{ans.selected_answer || "Not answered"}</span> &middot;{" "}
              Correct answer: <span className="font-semibold text-emerald-700">{ans.correct_answer}</span>
              {ans.source_page ? ` · Source Page ${ans.source_page}` : ""}
            </div>
            {ans.explanation && (
              <div className="text-xs bg-slate-50 p-2.5 rounded text-slate-700 border border-slate-100">
                <span className="font-semibold">Explanation:</span> {ans.explanation}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
