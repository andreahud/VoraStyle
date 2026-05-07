import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import api, { formatApiError, resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { toast } from "sonner";
import { Trash2, Shield, Star } from "lucide-react";

const SectionLabel = ({ children }) => (
  <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-[#E03C31] mb-3">{children}</div>
);

function StatCard({ label, value, sub }) {
  return (
    <div className="bg-white border border-[#EFEFEF] p-5">
      <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">{label}</div>
      <div className="font-heading text-4xl mt-2">{value}</div>
      {sub && <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1">{sub}</div>}
    </div>
  );
}

export default function Admin() {
  const { user, loading } = useAuth();
  const [tab, setTab] = useState("stats");
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [sets, setSets] = useState([]);
  const [busy, setBusy] = useState(false);
  const [selectedIds, setSelectedIds] = useState(new Set());

  const loadAll = async () => {
    try {
      const [s, u, st] = await Promise.all([
        api.get("/admin/stats"),
        api.get("/admin/users?limit=300"),
        api.get("/admin/sets?limit=300"),
      ]);
      setStats(s.data); setUsers(u.data); setSets(st.data);
      setSelectedIds(new Set());
    } catch (e) {
      toast.error(formatApiError(e));
    }
  };

  useEffect(() => {
    if (!loading && user?.role === "admin") loadAll();
  }, [loading, user]);

  if (loading) return <div className="min-h-[60vh] flex items-center justify-center font-mono text-xs uppercase tracking-widest">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== "admin") {
    return (
      <div className="min-h-[60vh] flex items-center justify-center px-6">
        <div className="max-w-md text-center bg-white border border-[#EFEFEF] p-10">
          <Shield className="w-8 h-8 text-[#E03C31] mx-auto" />
          <h2 className="font-heading text-3xl mt-4">Admin only</h2>
          <p className="font-body text-sm text-[#595959] mt-3">
            You're signed in as <strong>@{user.username}</strong> but this page is for admins only.
          </p>
        </div>
      </div>
    );
  }

  const setRole = async (id, role) => {
    setBusy(true);
    try {
      await api.post(`/admin/users/${id}/role?role=${role}`);
      toast.success(`Role set to ${role}`);
      await loadAll();
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const deleteUser = async (id, username) => {
    if (!window.confirm(`Delete @${username} and all their sets? This cannot be undone.`)) return;
    setBusy(true);
    try {
      await api.delete(`/admin/users/${id}`);
      toast.success("User deleted");
      await loadAll();
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const bulkDelete = async () => {
    const ids = Array.from(selectedIds).filter(id => id !== user.id);
    if (ids.length === 0) { toast.error("Select at least one user"); return; }
    if (!window.confirm(`Delete ${ids.length} user${ids.length === 1 ? "" : "s"} and all their content? This cannot be undone.`)) return;
    setBusy(true);
    try {
      const { data } = await api.post(`/admin/users/bulk-delete`, { user_ids: ids });
      toast.success(`Deleted ${data.deleted} user${data.deleted === 1 ? "" : "s"}`);
      await loadAll();
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const toggleSelect = (id) => {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  const selectAllVisible = () => {
    const eligible = users.filter(u => u.id !== user.id).map(u => u.id);
    setSelectedIds(new Set(eligible));
  };
  const clearSelection = () => setSelectedIds(new Set());

  const deleteSet = async (id, title) => {
    if (!window.confirm(`Delete the set "${title}"?`)) return;
    setBusy(true);
    try {
      await api.delete(`/admin/sets/${id}`);
      toast.success("Set deleted");
      await loadAll();
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const toggleFeature = async (id, current) => {
    setBusy(true);
    try {
      await api.post(`/admin/sets/${id}/feature?featured=${!current}`);
      toast.success(!current ? "Featured" : "Unfeatured");
      await loadAll();
    } catch (e) { toast.error(formatApiError(e)); }
    finally { setBusy(false); }
  };

  const tabBtn = (key, label) => (
    <button
      key={key}
      data-testid={`admin-tab-${key}`}
      onClick={() => setTab(key)}
      className={`px-4 py-2 font-mono text-[11px] uppercase tracking-[0.2em] border ${tab === key ? "bg-[#1A1A1A] text-white border-[#1A1A1A]" : "bg-white border-[#E5E5E5] hover:border-[#1A1A1A]"}`}
    >
      {label}
    </button>
  );

  const roleBadgeColor = (r) => r === "admin" ? "text-[#E03C31]" : r === "curator" ? "text-[#1A1A1A]" : "text-[#595959]";

  return (
    <div className="bg-[#FAFAFA] min-h-screen">
      <section className="max-w-[1400px] mx-auto px-6 py-12">
        <div className="border-b border-[#E5E5E5] pb-6 mb-8 flex items-end justify-between flex-wrap gap-4">
          <div>
            <SectionLabel>◇ Admin Console</SectionLabel>
            <h1 className="font-heading text-5xl tracking-tight">VoraStyle Studio</h1>
            <p className="font-body text-[#595959] mt-2">Signed in as <strong>@{user.username}</strong> · role: <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#E03C31]">{user.role}</span></p>
          </div>
          <div className="flex gap-2">{[["stats", "Stats"], ["users", `Users (${users.length})`], ["sets", `Sets (${sets.length})`]].map(([k, l]) => tabBtn(k, l))}</div>
        </div>

        {tab === "stats" && stats && (
          <div data-testid="admin-stats" className="space-y-8">
            <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
              <StatCard label="Users" value={stats.users} sub={`${stats.admins} admin`} />
              <StatCard label="Sets" value={stats.sets} sub={`${stats.featured_sets} featured`} />
              <StatCard label="Products" value={stats.products} />
              <StatCard label="Likes" value={stats.engagement.likes} sub={`${stats.engagement.comments} comments`} />
              <StatCard label="Donations" value={`$${stats.donations.total}`} sub={`${stats.donations.count} tips`} />
            </div>
            <div className="bg-white border border-[#EFEFEF] p-6">
              <SectionLabel>§ Engagement glance</SectionLabel>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mt-2">
                <div><div className="font-heading text-3xl">{((stats.engagement.likes / Math.max(stats.sets, 1))).toFixed(1)}</div><div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1">Likes / set</div></div>
                <div><div className="font-heading text-3xl">{((stats.engagement.comments / Math.max(stats.sets, 1))).toFixed(1)}</div><div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1">Comments / set</div></div>
                <div><div className="font-heading text-3xl">{((stats.sets / Math.max(stats.users, 1))).toFixed(1)}</div><div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1">Sets / user</div></div>
                <div><div className="font-heading text-3xl">{stats.donations.count > 0 ? `$${(stats.donations.total / stats.donations.count).toFixed(2)}` : "$0"}</div><div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1">Avg tip</div></div>
              </div>
            </div>
          </div>
        )}

        {tab === "users" && (
          <div data-testid="admin-users" className="bg-white border border-[#EFEFEF]">
            {/* Bulk actions toolbar */}
            <div className="flex items-center justify-between gap-3 px-5 py-3 border-b border-[#EFEFEF] bg-[#FAFAFA] flex-wrap">
              <div className="flex items-center gap-3 font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">
                <button data-testid="admin-users-select-all" onClick={selectAllVisible} className="hover:text-[#1A1A1A]">Select all</button>
                <span>·</span>
                <button data-testid="admin-users-clear" onClick={clearSelection} className="hover:text-[#1A1A1A]">Clear</button>
                <span className="ml-2 text-[#1A1A1A]">{selectedIds.size} selected</span>
              </div>
              <button
                data-testid="admin-users-bulk-delete"
                disabled={busy || selectedIds.size === 0}
                onClick={bulkDelete}
                className="px-3 py-1.5 border border-[#E03C31] text-[#E03C31] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#E03C31] hover:text-white disabled:opacity-40 inline-flex items-center gap-1"
              >
                <Trash2 className="w-3 h-3" /> Delete selected
              </button>
            </div>

            <div className="grid grid-cols-[40px_1fr_1.2fr_110px_90px_80px_220px] gap-3 px-5 py-3 border-b border-[#EFEFEF] font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">
              <div></div><div>Username</div><div>Email</div><div>Role</div><div>Plan</div><div>Sets</div><div>Actions</div>
            </div>
            {users.map((u) => {
              const isSelf = u.id === user.id;
              return (
                <div key={u.id} className="grid grid-cols-[40px_1fr_1.2fr_110px_90px_80px_220px] gap-3 px-5 py-3 border-b border-[#EFEFEF] items-center text-sm">
                  <div>
                    <input
                      type="checkbox"
                      data-testid={`admin-user-checkbox-${u.id}`}
                      disabled={isSelf}
                      checked={selectedIds.has(u.id)}
                      onChange={() => toggleSelect(u.id)}
                      className="w-4 h-4 accent-[#E03C31] disabled:opacity-30"
                      aria-label={`Select ${u.username}`}
                    />
                  </div>
                  <div className="font-body truncate">@{u.username}{isSelf && <span className="ml-2 font-mono text-[9px] uppercase tracking-[0.2em] text-[#E03C31]">(you)</span>}</div>
                  <div className="font-mono text-[11px] truncate">{u.email}</div>
                  <div className={`font-mono text-[10px] uppercase tracking-[0.2em] ${roleBadgeColor(u.role)}`}>{u.role || "user"}</div>
                  <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959]">{u.plan}</div>
                  <div className="font-body">{u.sets_count}</div>
                  <div className="flex gap-1.5 flex-wrap">
                    {u.role !== "curator" && (
                      <button
                        data-testid={`make-curator-${u.id}`}
                        disabled={busy}
                        onClick={() => setRole(u.id, "curator")}
                        className="px-2 py-1 border border-[#1A1A1A] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#1A1A1A] hover:text-white"
                      >
                        Curator
                      </button>
                    )}
                    {u.role !== "admin" && (
                      <button
                        data-testid={`make-admin-${u.id}`}
                        disabled={busy}
                        onClick={() => setRole(u.id, "admin")}
                        className="px-2 py-1 border border-[#E03C31] text-[#E03C31] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#E03C31] hover:text-white"
                      >
                        Admin
                      </button>
                    )}
                    {(u.role === "admin" || u.role === "curator") && (
                      <button
                        data-testid={`demote-${u.id}`}
                        disabled={busy || isSelf}
                        onClick={() => setRole(u.id, "user")}
                        className="px-2 py-1 border border-[#E5E5E5] text-[10px] font-mono uppercase tracking-[0.2em] text-[#595959] disabled:opacity-50"
                      >
                        Demote
                      </button>
                    )}
                    <button
                      data-testid={`del-user-${u.id}`}
                      disabled={busy || isSelf}
                      onClick={() => deleteUser(u.id, u.username)}
                      className="px-2 py-1 border border-[#E03C31] text-[#E03C31] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#E03C31] hover:text-white disabled:opacity-50 inline-flex items-center gap-1"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              );
            })}
            {users.length === 0 && <div className="px-5 py-8 text-center font-body text-[#595959]">No users.</div>}
          </div>
        )}

        {tab === "sets" && (
          <div data-testid="admin-sets" className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sets.map((s) => (
              <div key={s.id} className="bg-white border border-[#EFEFEF]">
                <div className="aspect-[4/3] bg-[#FAFAFA] relative overflow-hidden">
                  {s.cover_image && <img src={resolveImageUrl(s.cover_image)} alt="" className="w-full h-full object-cover" />}
                  {s.featured && <div className="absolute top-2 left-2 px-1.5 py-0.5 bg-[#E03C31] text-white font-mono text-[9px] uppercase tracking-[0.2em]">Featured</div>}
                </div>
                <div className="p-3">
                  <div className="font-heading text-lg leading-tight truncate">{s.title}</div>
                  <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-[#595959] mt-1 truncate">@{s.author?.username || "?"} · {s.category} · {s.items?.length || 0} items</div>
                  <div className="flex gap-1 mt-2">
                    <button data-testid={`feature-${s.id}`} disabled={busy} onClick={() => toggleFeature(s.id, s.featured)} className="flex-1 px-2 py-1.5 border border-[#1A1A1A] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#1A1A1A] hover:text-white inline-flex items-center justify-center gap-1">
                      <Star className={`w-3 h-3 ${s.featured ? "fill-current" : ""}`} /> {s.featured ? "Unfeature" : "Feature"}
                    </button>
                    <button data-testid={`del-set-${s.id}`} disabled={busy} onClick={() => deleteSet(s.id, s.title)} className="px-2 py-1.5 border border-[#E03C31] text-[#E03C31] text-[10px] font-mono uppercase tracking-[0.2em] hover:bg-[#E03C31] hover:text-white inline-flex items-center gap-1">
                      <Trash2 className="w-3 h-3" /> Delete
                    </button>
                  </div>
                </div>
              </div>
            ))}
            {sets.length === 0 && <div className="col-span-full text-center font-body text-[#595959] py-10">No sets.</div>}
          </div>
        )}
      </section>
    </div>
  );
}
