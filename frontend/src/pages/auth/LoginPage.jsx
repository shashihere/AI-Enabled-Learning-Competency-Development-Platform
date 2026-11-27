import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

const DEMO_ACCOUNTS = [
  { label: "Employee (Statistical Officer)", username: "employee", password: "Password@123" },
  { label: "Admin (Platform & Training)", username: "admin", password: "Password@123" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(username, password);
      if (user.role === "admin") {
        navigate("/admin/dashboard");
      } else {
        navigate("/dashboard");
      }
    } catch (err) {
      setError(err.response?.data?.detail || "Login failed. Check your credentials.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="max-w-4xl w-full grid md:grid-cols-2 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="bg-[#0f2942] text-white p-8 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/10 text-emerald-300 text-xs font-medium mb-6">
              <Sparkles size={14} /> Powered by Hugging Face Free LLM &amp; RAG
            </div>
            <h1 className="text-2xl font-bold leading-snug mb-3">
              India&apos;s Official Statistical System
            </h1>
            <p className="text-slate-200 text-sm leading-relaxed">
              AI-enabled Competency Gap Analysis, Personalized iGOT &amp; NSSTA Learning Recommendations, and Automated Assessment Generation.
            </p>
          </div>

          <div className="mt-8 pt-6 border-t border-white/15">
            <div className="text-xs uppercase tracking-wider text-slate-300 font-semibold mb-2">
              Quick Demo Credentials (Password@123)
            </div>
            <div className="grid grid-cols-1 gap-1.5">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  onClick={() => {
                    setUsername(acc.username);
                    setPassword(acc.password);
                  }}
                  className="text-left text-xs px-3 py-2 rounded-lg bg-white/10 hover:bg-white/20 transition-colors flex justify-between items-center"
                >
                  <span>{acc.label}</span>
                  <span className="font-mono text-emerald-300">{acc.username}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="p-8 flex flex-col justify-center">
          <div className="flex items-center gap-2 text-[#0f2942] mb-1">
            <ShieldCheck size={22} className="text-emerald-700" />
            <h2 className="text-xl font-bold">Sign in to Portal</h2>
          </div>
          <p className="text-sm text-slate-500 mb-6">
            Access your competency profile, assessments, and learning paths.
          </p>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Username or Official Email
              </label>
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="e.g. employee"
                className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#0f2942]"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Password
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full px-3.5 py-2.5 rounded-lg border border-slate-300 text-sm focus:outline-none focus:ring-2 focus:ring-[#0f2942]"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-lg bg-[#0f2942] hover:bg-[#183b5c] text-white font-semibold text-sm transition-colors disabled:opacity-60"
            >
              {submitting ? "Signing in..." : "Sign In"}
            </button>
          </form>

          <p className="text-sm text-slate-600 mt-6 text-center">
            New officer?{" "}
            <Link to="/register" className="text-emerald-700 font-semibold hover:underline">
              Create Employee Account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
