import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

export default function EmployeeDashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [startingBaseline, setStartingBaseline] = useState(false);

  useEffect(() => {
    api
      .get("analytics/dashboard/")
      .then((res) => setData(res.data?.employee))
      .finally(() => setLoading(false));
  }, []);

  const handleStartBaseline = async () => {
    setStartingBaseline(true);
    try {
      const res = await api.post("competencies/baseline/");
      navigate(`/assessments/${res.data.assessment_id}/take`);
    } catch (err) {
      alert(err.response?.data?.detail || "Unable to launch baseline assessment.");
    } finally {
      setStartingBaseline(false);
    }
  };

  if (loading) {
    return <div className="p-8 text-sm text-slate-500">Loading your learning dashboard...</div>;
  }

  const gaps = data?.competency_gaps || [];
  const radarData = gaps.map((g) => ({
    subject: g.competency_name.split(" ").slice(0, 2).join(" "),
    current: g.current_level,
    target: g.required_level,
  }));

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">
            Welcome back, {user?.first_name || user?.username}!
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            {user?.profile?.designation_title || "Designation Unassigned"} &middot;{" "}
            {user?.profile?.department_name || "Division Unassigned"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleStartBaseline}
            disabled={startingBaseline}
            className="px-4 py-2 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white text-sm font-medium inline-flex items-center gap-2"
          >
            <ClipboardCheck size={16} />
            {startingBaseline ? "Preparing..." : "Take Baseline Assessment"}
          </button>
          <Link
            to="/recommendations"
            className="px-4 py-2 rounded-lg border border-emerald-700 text-emerald-700 hover:bg-emerald-50 text-sm font-medium inline-flex items-center gap-1.5"
          >
            View Learning Path <ArrowRight size={15} />
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Overall Competency</span>
            <Award size={18} className="text-[#0f2942]" />
          </div>
          <div className="text-2xl font-bold text-[#0f2942] mt-2">
            {data?.overall_competency_score ?? 0}%
          </div>
          <div className="text-xs text-slate-500 mt-1">
            Across {data?.total_competencies ?? 0} role competencies
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Skills Below Target</span>
            <AlertTriangle size={18} className="text-amber-600" />
          </div>
          <div className="text-2xl font-bold text-amber-700 mt-2">
            {data?.skills_below_target ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">Prioritized in your learning path</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Courses Completed</span>
            <CheckCircle2 size={18} className="text-emerald-700" />
          </div>
          <div className="text-2xl font-bold text-emerald-700 mt-2">
            {data?.courses_completed ?? 0}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {data?.courses_active ?? 0} currently in progress
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between text-slate-500 text-xs font-semibold uppercase">
            <span>Avg Assessment Score</span>
            <TrendingUp size={18} className="text-[#0f2942]" />
          </div>
          <div className="text-2xl font-bold text-[#0f2942] mt-2">
            {data?.average_assessment_score ?? 0}%
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {data?.assessments_taken ?? 0} assessments submitted
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-4">
            Competency Level vs. Role Target (1–5 Scale)
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radarData}>
                <PolarGrid stroke="#e2e8f0" />
                <PolarAngleAxis dataKey="subject" tick={{ fontSize: 11, fill: "#334155" }} />
                <PolarRadiusAxis domain={[0, 5]} tickCount={6} tick={{ fontSize: 10 }} />
                <Radar name="Current Level" dataKey="current" stroke="#0f2942" fill="#0f2942" fillOpacity={0.35} />
                <Radar name="Target Level" dataKey="target" stroke="#047857" fill="#10b981" fillOpacity={0.2} />
                <Legend />
                <Tooltip />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-4">
            Competency Score Breakdown (%)
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gaps} margin={{ left: 0, right: 12, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis
                  dataKey="competency_code"
                  tick={{ fontSize: 11, fill: "#475569" }}
                />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="score" name="Score (%)" fill="#0f2942" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Top Gaps & Recommended Learning */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-[#0f2942]">Priority Competency Gaps</h2>
            <Link to="/competencies" className="text-xs font-semibold text-emerald-700 hover:underline">
              Full Report
            </Link>
          </div>
          <div className="space-y-3">
            {gaps.map((g) => (
              <div key={g.competency_id} className="p-3 rounded-lg bg-slate-50 border border-slate-100">
                <div className="flex items-center justify-between text-sm font-medium">
                  <span className="text-slate-800">{g.competency_name}</span>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                      g.gap > 0 ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"
                    }`}
                  >
                    Current {g.current_level} · Target {g.required_level}
                  </span>
                </div>
                <div className="w-full bg-slate-200 h-2 rounded-full mt-2 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${g.gap > 0 ? "bg-[#0f2942]" : "bg-emerald-600"}`}
                    style={{ width: `${Math.min(100, g.score)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-[#0f2942]">Top Recommended Courses</h2>
            <Link to="/recommendations" className="text-xs font-semibold text-emerald-700 hover:underline">
              Explore All
            </Link>
          </div>
          <div className="space-y-3">
            {(data?.recommended_courses || []).map((rec, idx) => (
              <div key={idx} className="p-3.5 rounded-lg border border-slate-200 flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-[#0f2942] text-white">
                      Match {rec.recommendation_score}%
                    </span>
                    <span className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 uppercase">
                      {rec.source_type === "igot" ? "iGOT Karmayogi" : "Internal"}
                    </span>
                  </div>
                  <div className="font-semibold text-sm text-slate-800 mt-1.5">{rec.title}</div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {rec.competency_name} &middot; {rec.difficulty} &middot; {rec.duration_hours} hrs
                  </div>
                </div>
                <BookOpen size={18} className="text-slate-400 shrink-0 mt-1" />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
