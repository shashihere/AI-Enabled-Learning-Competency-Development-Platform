import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [departments, setDepartments] = useState([]);
  const [designations, setDesignations] = useState([]);
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    phone: "",
    employee_code: "",
    department: "",
    designation: "",
    location: "",
    years_of_experience: 0,
    bio: "",
  });
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    Promise.all([api.get("organization/departments/"), api.get("organization/designations/")])
      .then(([dpt, dsg]) => {
        setDepartments(dpt.data || []);
        setDesignations(dsg.data || []);
      });
  }, []);

  useEffect(() => {
    if (user) {
      setForm({
        first_name: user.first_name || "",
        last_name: user.last_name || "",
        phone: user.phone || "",
        employee_code: user.employee_code || "",
        department: user.profile?.department || "",
        designation: user.profile?.designation || "",
        location: user.profile?.location || "",
        years_of_experience: user.profile?.years_of_experience || 0,
        bio: user.profile?.bio || "",
      });
    }
  }, [user]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSavedMsg("");
    await api.patch("accounts/profile/", {
      ...form,
      department: form.department ? Number(form.department) : null,
      designation: form.designation ? Number(form.designation) : null,
      years_of_experience: Number(form.years_of_experience || 0),
    });
    await refreshUser();
    setSavedMsg("Profile updated successfully.");
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 max-w-3xl">
      <h1 className="text-xl font-bold text-[#0f2942]">My Profile &amp; Role Assignment</h1>
      <p className="text-sm text-slate-600 mt-1 mb-6">
        Your department and designation determine your target competency framework.
      </p>

      {savedMsg && (
        <div className="mb-4 p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
          {savedMsg}
        </div>
      )}

      <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">First Name</label>
          <input
            value={form.first_name}
            onChange={(e) => setForm({ ...form, first_name: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name</label>
          <input
            value={form.last_name}
            onChange={(e) => setForm({ ...form, last_name: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Department / Division</label>
          <select
            value={form.department}
            onChange={(e) => setForm({ ...form, department: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">Select department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Designation</label>
          <select
            value={form.designation}
            onChange={(e) => setForm({ ...form, designation: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
          >
            <option value="">Select designation</option>
            {designations.map((d) => (
              <option key={d.id} value={d.id}>{d.title}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Employee Code</label>
          <input
            value={form.employee_code}
            onChange={(e) => setForm({ ...form, employee_code: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Office Location</label>
          <input
            value={form.location}
            onChange={(e) => setForm({ ...form, location: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
          <input
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Years of Experience</label>
          <input
            type="number"
            min="0"
            value={form.years_of_experience}
            onChange={(e) => setForm({ ...form, years_of_experience: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div className="sm:col-span-2">
          <label className="block text-xs font-semibold text-slate-700 mb-1">Bio / Specialization</label>
          <textarea
            rows={3}
            value={form.bio}
            onChange={(e) => setForm({ ...form, bio: e.target.value })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
          />
        </div>
        <div className="sm:col-span-2">
          <button type="submit" className="px-5 py-2 rounded-lg bg-[#0f2942] text-white text-sm font-semibold">
            Save Profile
          </button>
        </div>
      </form>
    </div>
  );
}
