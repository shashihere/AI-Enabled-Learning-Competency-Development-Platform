import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Bookmark, CheckCircle2, Clock } from "lucide-react";
import api from "../../services/api";

export default function TakeAssessmentPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [session, setSession] = useState(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState({});
  const [flagged, setFlagged] = useState({});
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .post(`assessments/${id}/start/`)
      .then((res) => {
        setSession(res.data);
        setSecondsLeft((res.data.assessment?.time_limit_minutes || 20) * 60);
      })
      .catch((err) => {
        setError(err.response?.data?.detail || "Unable to start assessment.");
      });
  }, [id]);

  const handleSubmit = useCallback(
    async (timedOut = false) => {
      if (!session || submitting) return;
      setSubmitting(true);
      try {
        await api.post(`assessments/${id}/submit/`, {
          attempt_id: session.attempt_id,
          answers,
          timed_out: timedOut,
        });
        navigate(`/assessments/${id}/results`);
      } catch (err) {
        setError(err.response?.data?.detail || "Submission failed.");
        setSubmitting(false);
      }
    },
    [session, submitting, id, answers, navigate]
  );

  useEffect(() => {
    if (!session || secondsLeft <= 0) return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleSubmit(true);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [session, secondsLeft, handleSubmit]);

  if (error) {
    return (
      <div className="bg-white border border-red-200 rounded-xl p-6 text-red-700 text-sm">
        {error}
      </div>
    );
  }
  if (!session) return <div className="p-6 text-sm text-slate-500">Preparing assessment questions...</div>;

  const questions = session.questions || [];
  const q = questions[currentIdx];
  const mins = Math.floor(secondsLeft / 60);
  const secs = String(secondsLeft % 60).padStart(2, "0");

  return (
    <div className="space-y-5">
      <div className="bg-white border border-slate-200 rounded-xl p-5 flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-lg font-bold text-[#0f2942]">{session.assessment?.title}</h1>
          <p className="text-xs text-slate-500">
            Question {currentIdx + 1} of {questions.length} &middot; {q?.competency_name || "General"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span
            className={`px-3 py-1.5 rounded-lg text-sm font-mono font-bold inline-flex items-center gap-1.5 ${
              secondsLeft < 120 ? "bg-red-50 text-red-700" : "bg-slate-100 text-[#0f2942]"
            }`}
          >
            <Clock size={16} /> {mins}:{secs}
          </span>
          <button
            onClick={() => handleSubmit(false)}
            disabled={submitting}
            className="px-4 py-2 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white text-sm font-semibold inline-flex items-center gap-1.5"
          >
            <CheckCircle2 size={16} /> {submitting ? "Submitting..." : "Submit Assessment"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
        {/* Question Card */}
        <div className="lg:col-span-3 bg-white border border-slate-200 rounded-xl p-6 space-y-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded bg-slate-100 text-slate-700 capitalize">
              {q.difficulty} &middot; {q.question_type.replace("_", " ")}
            </span>
            <button
              type="button"
              onClick={() => setFlagged({ ...flagged, [q.id]: !flagged[q.id] })}
              className={`text-xs px-2.5 py-1 rounded-lg border inline-flex items-center gap-1 ${
                flagged[q.id]
                  ? "bg-amber-50 border-amber-300 text-amber-800"
                  : "border-slate-200 text-slate-600"
              }`}
            >
              <Bookmark size={13} /> {flagged[q.id] ? "Marked for Review" : "Mark for Review"}
            </button>
          </div>

          <div className="text-base font-semibold text-slate-900 leading-relaxed">
            {currentIdx + 1}. {q.question_text}
          </div>

          {q.question_type === "fill_blank" ? (
            <input
              type="text"
              value={answers[q.id] || ""}
              onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })}
              placeholder="Type your answer..."
              className="w-full px-4 py-2.5 rounded-lg border border-slate-300 text-sm"
            />
          ) : (
            <div className="space-y-2.5">
              {q.options.map((opt) => {
                const selected = answers[q.id] === opt.option_key;
                return (
                  <button
                    key={opt.option_key}
                    type="button"
                    onClick={() => setAnswers({ ...answers, [q.id]: opt.option_key })}
                    className={`w-full text-left px-4 py-3 rounded-lg border text-sm transition-colors flex items-start gap-3 ${
                      selected
                        ? "border-[#0f2942] bg-[#0f2942]/5 font-medium text-[#0f2942]"
                        : "border-slate-200 hover:bg-slate-50 text-slate-800"
                    }`}
                  >
                    <span
                      className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                        selected ? "bg-[#0f2942] text-white" : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {opt.option_key}
                    </span>
                    <span>{opt.option_text}</span>
                  </button>
                );
              })}
            </div>
          )}

          <div className="flex justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              disabled={currentIdx === 0}
              onClick={() => setCurrentIdx((i) => i - 1)}
              className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={currentIdx === questions.length - 1}
              onClick={() => setCurrentIdx((i) => i + 1)}
              className="px-4 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-medium disabled:opacity-40"
            >
              Next Question
            </button>
          </div>
        </div>

        {/* Question Navigator */}
        <div className="bg-white border border-slate-200 rounded-xl p-5 h-fit">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
            Question Navigator
          </h2>
          <div className="grid grid-cols-5 gap-2">
            {questions.map((item, idx) => {
              const answered = Boolean(answers[item.id]);
              const isFlag = Boolean(flagged[item.id]);
              return (
                <button
                  key={item.id}
                  onClick={() => setCurrentIdx(idx)}
                  className={`h-9 rounded-lg text-xs font-bold border transition-colors ${
                    idx === currentIdx
                      ? "ring-2 ring-[#0f2942] border-[#0f2942]"
                      : "border-slate-200"
                  } ${
                    isFlag
                      ? "bg-amber-100 text-amber-800"
                      : answered
                      ? "bg-emerald-600 text-white"
                      : "bg-slate-50 text-slate-700"
                  }`}
                >
                  {idx + 1}
                </button>
              );
            })}
          </div>
          <div className="mt-4 space-y-1 text-[11px] text-slate-500">
            <div>Green: Answered &middot; Amber: Marked &middot; Gray: Pending</div>
          </div>
        </div>
      </div>
    </div>
  );
}
