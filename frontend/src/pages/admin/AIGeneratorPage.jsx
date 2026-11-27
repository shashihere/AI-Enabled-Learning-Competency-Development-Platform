import { useEffect, useState } from "react";
import { Check, RefreshCw, Sparkles, X } from "lucide-react";
import api from "../../services/api";

export default function AIGeneratorPage() {
  const [docs, setDocs] = useState([]);
  const [competencies, setCompetencies] = useState([]);
  const [banks, setBanks] = useState([]);
  const [form, setForm] = useState({
    document_id: "",
    question_bank_id: "",
    competency_id: "",
    num_questions: 5,
    difficulty: "medium",
    question_type: "mcq",
    topic: "",
    include_explanation: true,
    include_source: true,
  });
  const [generating, setGenerating] = useState(false);
  const [resultMeta, setResultMeta] = useState(null);
  const [generatedQuestions, setGeneratedQuestions] = useState([]);

  useEffect(() => {
    Promise.all([api.get("documents/"), api.get("competencies/"), api.get("question-banks/")]).then(
      ([dRes, cRes, bRes]) => {
        const docList = dRes.data || [];
        const compList = cRes.data || [];
        const bankList = bRes.data || [];
        setDocs(docList);
        setCompetencies(compList);
        setBanks(bankList);
        setForm((prev) => ({
          ...prev,
          document_id: docList[0]?.id || "",
          competency_id: compList[0]?.id || "",
          question_bank_id: bankList[0]?.id || "",
        }));
      }
    );
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    setResultMeta(null);
    try {
      const res = await api.post("ai/generate-questions/", {
        ...form,
        document_id: Number(form.document_id),
        question_bank_id: form.question_bank_id ? Number(form.question_bank_id) : null,
        competency_id: form.competency_id ? Number(form.competency_id) : null,
        num_questions: Number(form.num_questions),
      });
      setResultMeta(res.data);
      setGeneratedQuestions(res.data.questions || []);
    } catch (err) {
      alert(err.response?.data?.detail || "Question generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  const handleApprove = async (id) => {
    const res = await api.post(`questions/${id}/approve/`);
    setGeneratedQuestions((prev) => prev.map((q) => (q.id === id ? res.data : q)));
  };

  const handleReject = async (id) => {
    const res = await api.post(`questions/${id}/reject/`);
    setGeneratedQuestions((prev) => prev.map((q) => (q.id === id ? res.data : q)));
  };

  const handleRegenerate = async (id) => {
    const res = await api.post("ai/regenerate-question/", { question_id: id });
    setGeneratedQuestions((prev) => prev.map((q) => (q.id === id ? res.data : q)));
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <h1 className="text-xl font-bold text-[#0f2942] flex items-center gap-2">
          <Sparkles size={20} className="text-emerald-700" /> AI Question &amp; MCQ Generator (Hugging Face LLM)
        </h1>
        <p className="text-sm text-slate-600 mt-1 mb-5">
          Retrieve relevant document chunks via RAG and generate validated, competency-mapped questions for admin approval.
        </p>

        <form onSubmit={handleGenerate} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Source Document</label>
            <select
              required
              value={form.document_id}
              onChange={(e) => setForm({ ...form, document_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {docs.map((d) => (
                <option key={d.id} value={d.id}>{d.title}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Target Question Bank</label>
            <select
              value={form.question_bank_id}
              onChange={(e) => setForm({ ...form, question_bank_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="">Auto-create for document</option>
              {banks.map((b) => (
                <option key={b.id} value={b.id}>{b.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Competency</label>
            <select
              value={form.competency_id}
              onChange={(e) => setForm({ ...form, competency_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {competencies.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Question Type</label>
            <select
              value={form.question_type}
              onChange={(e) => setForm({ ...form, question_type: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="mcq">Multiple Choice (MCQ)</option>
              <option value="true_false">True / False</option>
              <option value="fill_blank">Fill in the Blank</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Difficulty</label>
            <select
              value={form.difficulty}
              onChange={(e) => setForm({ ...form, difficulty: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Count</label>
            <select
              value={form.num_questions}
              onChange={(e) => setForm({ ...form, num_questions: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
            >
              {[5, 10, 20, 30, 50].map((n) => (
                <option key={n} value={n}>{n} Questions</option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">Topic Focus (Optional)</label>
            <input
              value={form.topic}
              onChange={(e) => setForm({ ...form, topic: e.target.value })}
              placeholder="e.g. Stratified sampling, PPS, Hot-deck imputation"
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={generating || !form.document_id}
              className="w-full px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-sm font-semibold inline-flex items-center justify-center gap-2 disabled:opacity-60"
            >
              <Sparkles size={16} />
              {generating ? "Generating..." : "Generate Questions"}
            </button>
          </div>
        </form>

        {resultMeta && (
          <div className="mt-4 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs text-slate-700 flex flex-wrap justify-between gap-2">
            <span>
              Generated <strong>{resultMeta.generated_count}</strong> questions using{" "}
              <strong>{resultMeta.provider}</strong> ({resultMeta.model}).
            </span>
            {resultMeta.used_fallback && resultMeta.message && (
              <span className="text-amber-700">{resultMeta.message}</span>
            )}
          </div>
        )}
      </div>

      {/* Review Generated Questions */}
      {generatedQuestions.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-sm font-bold text-[#0f2942]">Trainer Review Queue</h2>
          {generatedQuestions.map((q) => (
            <div key={q.id} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-semibold uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-700 mr-2">
                    {q.question_type} &middot; {q.difficulty} &middot; v{q.version}
                  </span>
                  <span
                    className={`text-[11px] font-bold uppercase px-2 py-0.5 rounded ${
                      q.approval_status === "approved"
                        ? "bg-emerald-100 text-emerald-800"
                        : q.approval_status === "rejected"
                        ? "bg-red-100 text-red-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {q.approval_status}
                  </span>
                  <div className="font-semibold text-sm text-slate-900 mt-2">{q.question_text}</div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    onClick={() => handleApprove(q.id)}
                    className="p-1.5 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    title="Approve"
                  >
                    <Check size={16} />
                  </button>
                  <button
                    onClick={() => handleReject(q.id)}
                    className="p-1.5 rounded-lg bg-red-50 text-red-700 hover:bg-red-100"
                    title="Reject"
                  >
                    <X size={16} />
                  </button>
                  <button
                    onClick={() => handleRegenerate(q.id)}
                    className="p-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200"
                    title="Regenerate Question"
                  >
                    <RefreshCw size={15} />
                  </button>
                </div>
              </div>

              {q.options?.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                  {q.options.map((opt) => (
                    <div
                      key={opt.option_key}
                      className={`px-3 py-2 rounded border ${
                        opt.option_key === q.correct_answer
                          ? "border-emerald-300 bg-emerald-50 font-semibold text-emerald-900"
                          : "border-slate-200 text-slate-700"
                      }`}
                    >
                      {opt.option_key}. {opt.option_text}
                    </div>
                  ))}
                </div>
              )}

              <div className="text-xs text-slate-600">
                <strong>Answer:</strong> {q.correct_answer}
                {q.source_page ? ` · Source Page ${q.source_page}` : ""}
                {q.explanation && <div className="mt-1 text-slate-500">{q.explanation}</div>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
