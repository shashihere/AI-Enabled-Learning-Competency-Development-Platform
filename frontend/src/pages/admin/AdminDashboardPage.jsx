import { useEffect, useState } from "react";
import { Download, FileText, Sparkles, TrendingUp, Users } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api from "../../services/api";

const PIE_COLORS = ["#047857", "#d97706", "#dc2626"];

export default function AdminDashboardPage() {
  const [adminData, setAdminData] = useState(null);
  const [departments, setDepartments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.get("analytics/dashboard/"), api.get("analytics/departments/")])
      .then(([dashRes, deptRes]) => {
        setAdminData(dashRes.data?.admin || null);
        setDepartments(deptRes.data || []);
      })
      .finally(() => setLoading(false));
  }, []);

  const exportDepartmentReport = async () => {
    const res = await api.get("analytics/reports/?type=department&export=csv", { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", "department_competency_report.csv");
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading administrator analytics...</div>;
  if (!adminData) return <div className="p-6 text-sm text-slate-500">Admin analytics unavailable.</div>;

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">Training &amp; Competency Analytics</h1>
          <p className="text-sm text-slate-600 mt-1">
            Division-wide skill shortages, AI question bank metrics, and assessment performance.
          </p>
        </div>
        <button
          onClick={exportDepartmentReport}
          className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-sm font-medium inline-flex items-center gap-2"
        >
          <Download size={16} /> Export Department CSV
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Total Employees</span>
            <Users size={18} className="text-[#0f2942]" />
          </div>
          <div className="text-2xl font-bold text-[#0f2942] mt-2">{adminData.total_employees}</div>
          <div className="text-xs text-slate-500 mt-1">Across {adminData.total_departments} divisions</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex justify-between text-xs font-semibold uppercase text-slate-500">
            <span>AI Questions Generated</span>
            <Sparkles size={18} className="text-emerald-700" />
          </div>
          <div className="text-2xl font-bold text-emerald-700 mt-2">{adminData.ai_questions_total}</div>
          <div className="text-xs text-slate-500 mt-1">
            {adminData.pending_review_questions} pending admin approval
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Training Completion</span>
            <TrendingUp size={18} className="text-[#0f2942]" />
          </div>
          <div className="text-2xl font-bold text-[#0f2942] mt-2">{adminData.training_completion_rate}%</div>
          <div className="text-xs text-slate-500 mt-1">{adminData.total_courses} catalog courses</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Uploaded Materials</span>
            <FileText size={18} className="text-[#0f2942]" />
          </div>
          <div className="text-2xl font-bold text-[#0f2942] mt-2">{adminData.total_documents}</div>
          <div className="text-xs text-slate-500 mt-1">
            Avg assessment score: {adminData.average_assessment_score}%
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-4">Competency Gap Distribution</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={adminData.gap_distribution}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={55}
                  outerRadius={95}
                  paddingAngle={4}
                >
                  {(adminData.gap_distribution || []).map((_, index) => (
                    <Cell key={index} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-4">Department Average Competency (%)</h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={departments} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="code" tick={{ fontSize: 11 }} width={50} />
                <Tooltip />
                <Bar dataKey="avg_competency_score" name="Avg Competency %" fill="#0f2942" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Most Common Shortages */}
      <div className="bg-white border border-slate-200 rounded-xl p-5">
        <h2 className="text-sm font-bold text-[#0f2942] mb-3">Most Common Skill Shortages</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {(adminData.top_skill_shortages || []).map((s, idx) => (
            <div key={idx} className="p-3.5 rounded-lg bg-slate-50 border border-slate-200 flex justify-between items-center">
              <span className="text-sm font-medium text-slate-800">{s.competency}</span>
              <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 text-xs font-bold">
                {s.employees_below_target} below target
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
