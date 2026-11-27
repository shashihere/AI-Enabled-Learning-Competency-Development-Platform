import { useEffect, useState } from "react";
import { Check, Download, Plus, X } from "lucide-react";
import api from "../../services/api";

export default function QuestionBankPage() {
  const [questions, setQuestions] = useState([]);
  const [banks, setBanks] = useState([]);
  const [competencies, setCompetencies] = useState([]);
  const [filterStatus, setFilterStatus] = useState("");
  const [showManual, setShowManual] = useState(false);
  const [manual, setManual] = useState({
    question_bank: "",
    competency: "",
    question_text: "",
    difficulty: "medium",
    optA: "",
    optB: "",
    optC: "",
    optD: "",
    correct_answer: "A",
    explanation: "",
  });

  const loadAll = () => {
    Promise.all([
      api.get("questions/", { params: filterStatus ? { approval_status: filterStatus } : {} }),
      api.get("question-banks/"),
      api.get("competencies/"),
    ]).then(([qRes, bRes, cRes]) => {
      setQuestions(qRes.data || []);
      setBanks(bRes.data || []);
      setCompetencies(cRes.data || []);
      if (!manual.question_bank && bRes.data?.[0]) {
        setManual((m) => ({
          ...m,
          question_bank: bRes.data[0].id,
          competency: cRes.data?.[0]?.id || "",
        }));
      }
    });
  };

  useEffect(() => {
    loadAll();
  }, [filterStatus]);

  const handleAction = async (id, action) => {
    await api.post(`questions/${id}/${action}/`);
    loadAll();
  };

  const handleExportCsv = async () => {
    const res = await api.get("questions/export_csv/", { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "question_bank.csv");
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  const handleCreateManual = async (e) => {
    e.preventDefault();
    await api.post("questions/", {
      question_bank: Number(manual.question_bank),
      competency: manual.competency ? Number(manual.competency) : null,
      question_type: "mcq",
      question_text: manual.question_text,
      difficulty: manual.difficulty,
      correct_answer: manual.correct_answer,
      explanation: manual.explanation,
      options: [
        { option_key: "A", option_text: manual.optA },
        { option_key: "B", option_text: manual.optB },
        { option_key: "C", option_text: manual.optC },
        { option_key: "D", option_text: manual.optD },
      ],
    });
    setShowManual(false);
    setManual({ ...manual, question_text: "", optA: "", optB: "", optC: "", optD: "", explanation: "" });
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">Question Bank &amp; Approval</h1>
          <p className="text-sm text-slate-600 mt-1">
            Review AI-generated items, add manual questions, and export approved banks.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
          <button
            onClick={handleExportCsv}
            className="px-3.5 py-2 rounded-lg border border-slate-300 text-sm font-medium inline-flex items-center gap-1.5"
          >
            <Download size={15} /> Export CSV
          </button>
          <button
            onClick={() => setShowManual(!showManual)}
            className="px-4 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-medium inline-flex items-center gap-1.5"
          >
            <Plus size={16} /> Add Question
          </button>
        </div>
      </div>

      {showManual && (
        <form onSubmit={handleCreateManual} className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
          <h2 className="text-sm font-bold text-[#0f2942]">Create Manual MCQ</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <select
              value={manual.question_bank}
              onChange={(e) => setManual({ ...manual, question_bank: e.target.value })}
              className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {banks.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
            <select
              value={manual.competency}
              onChange={(e) => setManual({ ...manual, competency: e.target.value })}
              className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {competencies.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
            <select
              value={manual.difficulty}
              onChange={(e) => setManual({ ...manual, difficulty: e.target.value })}
              className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>
          <textarea
            required
            rows={2}
            placeholder="Question text..."
            value={manual.question_text}
            onChange={(e) => setManual({ ...manual, question_text: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required placeholder="Option A" value={manual.optA} onChange={(e) => setManual({ ...manual, optA: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            <input required placeholder="Option B" value={manual.optB} onChange={(e) => setManual({ ...manual, optB: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            <input required placeholder="Option C" value={manual.optC} onChange={(e) => setManual({ ...manual, optC: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
            <input required placeholder="Option D" value={manual.optD} onChange={(e) => setManual({ ...manual, optD: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <select value={manual.correct_answer} onChange={(e) => setManual({ ...manual, correct_answer: e.target.value })} className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white">
              <option value="A">Correct: A</option>
              <option value="B">Correct: B</option>
              <option value="C">Correct: C</option>
              <option value="D">Correct: D</option>
            </select>
            <input placeholder="Explanation" value={manual.explanation} onChange={(e) => setManual({ ...manual, explanation: e.target.value })} className="sm:col-span-2 px-3 py-2 rounded-lg border border-slate-300 text-sm" />
          </div>
          <button type="submit" className="px-4 py-2 rounded-lg bg-emerald-700 text-white text-sm font-semibold">
            Save Approved Question
          </button>
        </form>
      )}

      <div className="space-y-3">
        {questions.map((q) => (
          <div key={q.id} className="bg-white border border-slate-200 rounded-xl p-5 flex justify-between items-start gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
                <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 uppercase">{q.difficulty}</span>
                <span className="px-2 py-0.5 rounded bg-slate-100 text-[#0f2942]">
                  {q.competency_name || "General"}
                </span>
                {q.created_by_ai && (
                  <span className="px-2 py-0.5 rounded bg-indigo-50 text-indigo-700">AI Generated</span>
                )}
                <span
                  className={`px-2 py-0.5 rounded uppercase ${
                    q.approval_status === "approved"
                      ? "bg-emerald-100 text-emerald-800"
                      : q.approval_status === "rejected"
                      ? "bg-red-100 text-red-800"
                      : "bg-amber-100 text-amber-800"
                  }`}
                >
                  {q.approval_status}
                </span>
              </div>
              <div className="font-semibold text-sm text-slate-900 pt-1">{q.question_text}</div>
              <div className="text-xs text-slate-500">
                Answer: <strong className="text-emerald-700">{q.correct_answer}</strong>
                {q.explanation ? ` — ${q.explanation}` : ""}
              </div>
            </div>
            <div className="flex gap-1.5 shrink-0">
              {q.approval_status !== "approved" && (
                <button
                  onClick={() => handleAction(q.id, "approve")}
                  className="p-1.5 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                  title="Approve"
                >
                  <Check size={16} />
                </button>
              )}
              {q.approval_status !== "rejected" && (
                <button
                  onClick={() => handleAction(q.id, "reject")}
                  className="p-1.5 rounded-lg bg-red-50 text-red-700 hover:bg-red-100"
                  title="Reject"
                >
                  <X size={16} />
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
