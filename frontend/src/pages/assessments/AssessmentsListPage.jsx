import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Award, Clock, Play } from "lucide-react";
import api from "../../services/api";

export default function AssessmentsListPage() {
  const [assessments, setAssessments] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.get("assessments/"), api.get("assessments/my_attempts/")])
      .then(([aRes, attRes]) => {
        setAssessments(aRes.data || []);
        setAttempts(attRes.data || []);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading assessments...</div>;

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <h1 className="text-xl font-bold text-[#0f2942]">Online Assessments &amp; Practice Quizzes</h1>
        <p className="text-sm text-slate-600 mt-1">
          Complete baseline, training, and comprehensive evaluations to track your competency progress.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {assessments.map((a) => (
          <div key={a.id} className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-center justify-between text-xs mb-2">
                <span className="uppercase font-semibold px-2.5 py-0.5 rounded bg-emerald-50 text-emerald-700">
                  {a.assessment_type.replace("_", " ")}
                </span>
                <span className="inline-flex items-center gap-1 text-slate-500">
                  <Clock size={14} /> {a.time_limit_minutes} mins
                </span>
              </div>
              <h3 className="font-bold text-slate-900">{a.title}</h3>
              <p className="text-xs text-slate-600 mt-1">{a.description}</p>
              <div className="text-xs text-slate-500 mt-3">
                {a.question_count} Questions &middot; Passing Score: {a.passing_score}%
              </div>
            </div>
            <div className="flex items-center justify-between pt-3 border-t border-slate-100">
              <Link
                to={`/assessments/${a.id}/take`}
                className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-xs font-semibold inline-flex items-center gap-1.5"
              >
                <Play size={14} /> Start Assessment
              </Link>
              <Link
                to={`/assessments/${a.id}/results`}
                className="text-xs font-semibold text-emerald-700 hover:underline"
              >
                Past Results
              </Link>
            </div>
          </div>
        ))}
      </div>

      {attempts.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3 flex items-center gap-2">
            <Award size={17} /> Recent Assessment Attempts
          </h2>
          <div className="divide-y divide-slate-100">
            {attempts.map((att) => (
              <div key={att.id} className="py-3 flex items-center justify-between text-sm">
                <div>
                  <div className="font-semibold text-slate-800">{att.assessment_title}</div>
                  <div className="text-xs text-slate-500">
                    Status: {att.status} &middot; {att.marks_obtained}/{att.total_marks} marks
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  <span
                    className={`font-bold ${
                      att.percentage >= att.passing_score ? "text-emerald-700" : "text-amber-700"
                    }`}
                  >
                    {att.percentage}%
                  </span>
                  <Link
                    to={`/assessments/${att.assessment}/results`}
                    className="text-xs font-semibold text-[#0f2942] hover:underline"
                  >
                    Review
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
