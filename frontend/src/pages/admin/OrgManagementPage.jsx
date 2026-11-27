import { useEffect, useState } from "react";
import api from "../../services/api";

export default function OrgManagementPage() {
  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [competencies, setCompetencies] = useState([]);
  const [roleMaps, setRoleMaps] = useState([]);

  const load = () => {
    Promise.all([
      api.get("accounts/users/"),
      api.get("organization/departments/"),
      api.get("competencies/"),
      api.get("competencies/roles/"),
    ]).then(([u, d, c, r]) => {
      setUsers(u.data || []);
      setDepartments(d.data || []);
      setCompetencies(c.data || []);
      setRoleMaps(r.data || []);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const toggleActive = async (id) => {
    await api.post(`accounts/users/${id}/toggle_active/`);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-xl p-6">
        <h1 className="text-xl font-bold text-[#0f2942]">Organization, Users &amp; Competency Matrix</h1>
        <p className="text-sm text-slate-600 mt-1">
          Manage division personnel, active status, and role-level competency requirements.
        </p>
      </div>

      {/* Users Table */}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200 font-bold text-sm text-[#0f2942]">
          Employees &amp; Staff ({users.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">User</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Department</th>
                <th className="px-5 py-3">Designation</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-5 py-3 font-medium text-slate-900">
                    {u.first_name} {u.last_name} <span className="text-xs text-slate-400">({u.username})</span>
                  </td>
                  <td className="px-5 py-3 capitalize">{u.role.replace("_", " ")}</td>
                  <td className="px-5 py-3">{u.profile?.department_name || "—"}</td>
                  <td className="px-5 py-3">{u.profile?.designation_title || "—"}</td>
                  <td className="px-5 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${u.is_active ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"}`}>
                      {u.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td className="px-5 py-3">
                    <button
                      onClick={() => toggleActive(u.id)}
                      className="text-xs font-semibold text-[#0f2942] hover:underline"
                    >
                      {u.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Role Competency Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3">Divisions ({departments.length})</h2>
          <div className="space-y-2">
            {departments.map((d) => (
              <div key={d.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex justify-between text-sm">
                <span className="font-medium text-slate-800">{d.name} ({d.code})</span>
                <span className="text-xs text-slate-500">{d.employee_count} staff</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5">
          <h2 className="text-sm font-bold text-[#0f2942] mb-3">
            Role-Competency Requirements ({roleMaps.length} mappings across {competencies.length} skills)
          </h2>
          <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 text-xs">
            {roleMaps.map((rm) => (
              <div key={rm.id} className="py-2 flex justify-between">
                <span>
                  <strong>{rm.designation_title}</strong> &rarr; {rm.competency_name}
                </span>
                <span className="font-semibold text-emerald-700">Target Level {rm.required_level}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
