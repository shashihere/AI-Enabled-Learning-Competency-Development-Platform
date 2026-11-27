import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import api from "../../services/api";

export default function NotificationsPage() {
  const [items, setItems] = useState([]);

  const load = () => {
    api.get("notifications/").then((res) => setItems(res.data || []));
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id) => {
    await api.post(`notifications/${id}/mark_read/`);
    load();
  };

  const markAll = async () => {
    await api.post("notifications/mark_all_read/");
    load();
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-[#0f2942] flex items-center gap-2">
          <Bell size={20} /> Notifications
        </h1>
        <button
          onClick={markAll}
          className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 hover:bg-slate-50"
        >
          <CheckCheck size={15} /> Mark All Read
        </button>
      </div>

      {items.length === 0 ? (
        <div className="text-sm text-slate-500 py-6">No notifications yet.</div>
      ) : (
        <div className="divide-y divide-slate-100">
          {items.map((n) => (
            <div
              key={n.id}
              className={`py-3.5 px-3 rounded-lg flex items-start justify-between gap-4 ${
                n.is_read ? "opacity-75" : "bg-emerald-50/40"
              }`}
            >
              <div>
                <div className="font-semibold text-sm text-slate-900">{n.title}</div>
                <div className="text-xs text-slate-600 mt-0.5">{n.message}</div>
                {n.link && (
                  <Link to={n.link} className="text-xs font-semibold text-emerald-700 hover:underline mt-1 inline-block">
                    Open &rarr;
                  </Link>
                )}
              </div>
              {!n.is_read && (
                <button
                  onClick={() => markRead(n.id)}
                  className="text-xs font-semibold text-[#0f2942] hover:underline shrink-0"
                >
                  Mark Read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
