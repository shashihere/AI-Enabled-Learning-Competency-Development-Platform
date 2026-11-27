import { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import api from "../../services/api";

export default function AssessmentBuilderPage() {
  const [assessments, setAssessments] = useState([]);
  const [approvedQuestions, setApprovedQuestions] = useState([]);
  const [designations, setDesignations] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [selectedQIds, setSelectedQIds] = useState([]);
  const [form, setForm] = useState({
    title: "",
    description: "",
    assessment_type: "training",
    designation: "",
    department: "",
    time_limit_minutes: 25,
    passing_score: 60,
  });

  const loadData = () => {
    Promise.all([
      api.get("assessments/"),
      api.get("questions/?approval_status=approved"),
      api.get("organization/designations/"),
      api.get("organization/departments/"),
    ]).then(([aRes, qRes, dsgRes, dptRes]) => {
      setAssessments(aRes.data || []);
      setApprovedQuestions(qRes.data || []);
      setDesignations(dsgRes.data || []);
      setDepartments(dptRes.data || []);
    });
  };

  useEffect(() => {
    loadData();
  }, []);

  const toggleQuestion = (id) => {
    setSelectedQIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (selectedQIds.length === 0) {
      alert("Select at least one approved question.");
      return;
    }
    await api.post("assessments/", {
      ...form,
      designation: form.designation ? Number(form.designation) : null,
      department: form.department ? Number(form.department) : null,
      time_limit_minutes: Number(form.time_limit_minutes),
      passing_score: Number(form.passing_score),
      question_ids: selectedQIds,
    });
    setForm({ ...form, title: "", description: "" });
    setSelectedQIds([]);
    loadData();
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleCreate} className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
        <h1 className="text-xl font-bold text-[#0f2942]">Assessment Builder &amp; Assignment</h1>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <input
            required
            placeholder="Assessment Title"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm sm:col-span-2"
          />
          <select
            value={form.assessment_type}
            onChange={(e) => setForm({ ...form, assessment_type: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="baseline">Baseline Assessment</option>
            <option value="training">Training Assessment</option>
            <option value="practice">Practice Quiz</option>
            <option value="comprehensive">Comprehensive Assessment</option>
            <option value="post_training">Post-Training Assessment</option>
          </select>
          <select
            value={form.department}
            onChange={(e) => setForm({ ...form, department: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
          <select
            value={form.designation}
            onChange={(e) => setForm({ ...form, designation: e.target.value })}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">All Designations</option>
            {designations.map((d) => (
              <option key={d.id} value={d.id}>{d.title}</option>
            ))}
          </select>
          <input
            type="number"
            min={5}
            value={form.time_limit_minutes}
            onChange={(e) => setForm({ ...form, time_limit_minutes: e.target.value })}
            placeholder="Minutes"
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>

        <div>
          <div className="text-xs font-semibold text-slate-700 mb-2">
            Select Approved Questions ({selectedQIds.length} selected)
          </div>
          <div className="max-h-56 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
            {approvedQuestions.map((q) => (
              <label key={q.id} className="flex items-start gap-3 p-3 hover:bg-slate-50 cursor-pointer text-xs">
                <input
                  type="checkbox"
                  checked={selectedQIds.includes(q.id)}
                  onChange={() => toggleQuestion(q.id)}
                  className="mt-0.5"
                />
                <div>
                  <div className="font-medium text-slate-800">{q.question_text}</div>
                  <div className="text-slate-500">
                    {q.competency_name} &middot; {q.difficulty}
                  </div>
                </div>
              </label>
            ))}
          </div>
        </div>

        <button
          type="submit"
          className="px-4 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-semibold inline-flex items-center gap-1.5"
        >
          <Plus size={16} /> Publish Assessment
        </button>
      </form>

      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h2 className="text-sm font-bold text-[#0f2942] mb-3">Published Assessments</h2>
        <div className="divide-y divide-slate-100">
          {assessments.map((a) => (
            <div key={a.id} className="py-3 flex items-center justify-between text-sm">
              <div>
                <div className="font-semibold text-slate-800">{a.title}</div>
                <div className="text-xs text-slate-500">
                  {a.assessment_type} &middot; {a.question_count} questions &middot; {a.time_limit_minutes} mins
                </div>
              </div>
              <span className="text-xs px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                Published
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
