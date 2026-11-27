import { useEffect, useState } from "react";
import { Compass, ExternalLink, Search } from "lucide-react";
import api from "../../services/api";

export default function IGOTCatalogPage() {
  const [courses, setCourses] = useState([]);
  const [query, setQuery] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [loading, setLoading] = useState(true);

  const fetchCatalog = (q = query, diff = difficulty) => {
    setLoading(true);
    api
      .get("learning/igot/", { params: { q, difficulty: diff } })
      .then((res) => setCourses(res.data || []))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchCatalog("", "");
  }, []);

  const handleEnroll = async (igotId) => {
    await api.post("learning/enroll/", { igot_course_id: igotId });
    alert("Enrolled in sample iGOT Karmayogi learning record.");
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 mb-2">
              Sample iGOT Karmayogi Catalog Adapter (MVP)
            </div>
            <h1 className="text-xl font-bold text-[#0f2942]">iGOT Karmayogi Course Explorer</h1>
            <p className="text-sm text-slate-600 mt-1">
              Discover competency-mapped public-sector training resources. Official API sync requires authorized iGOT credentials.
            </p>
          </div>
          <Compass size={28} className="text-emerald-700" />
        </div>

        <div className="mt-5 flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search size={16} className="absolute left-3 top-3 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search iGOT courses (e.g. Pandas, Survey, National Accounts)..."
              className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </div>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">All Levels</option>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
          <button
            onClick={() => fetchCatalog(query, difficulty)}
            className="px-4 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-medium"
          >
            Filter
          </button>
        </div>
      </div>

      {loading ? (
        <div className="p-6 text-sm text-slate-500">Loading iGOT catalog...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {courses.map((c) => (
            <div key={c.id} className="bg-white border border-slate-200 rounded-xl p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between text-xs text-slate-500 mb-1.5">
                  <span className="font-mono font-semibold text-[#0f2942]">{c.course_id}</span>
                  <span className="capitalize px-2 py-0.5 rounded bg-slate-100">{c.difficulty}</span>
                </div>
                <h3 className="font-bold text-slate-900">{c.title}</h3>
                <p className="text-xs text-slate-600 mt-1">{c.description}</p>
                <div className="flex flex-wrap gap-1.5 mt-3">
                  {(c.competency_names || []).map((name, idx) => (
                    <span
                      key={idx}
                      className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-medium"
                    >
                      {name}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex items-center justify-between pt-3 border-t border-slate-100">
                <button
                  onClick={() => handleEnroll(c.id)}
                  className="px-3 py-1.5 rounded-lg bg-[#0f2942] text-white text-xs font-semibold"
                >
                  Track Enrollment
                </button>
                <a
                  href={c.course_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-semibold text-emerald-700 inline-flex items-center gap-1 hover:underline"
                >
                  Launch on iGOT <ExternalLink size={13} />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
