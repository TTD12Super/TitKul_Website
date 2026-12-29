import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { apiFetch } from "../lib/api";
import { useApp } from "../context/AppContext";
import {
  Badge,
  MediaUploadField,
  Modal,
  Pagination,
  Switch,
} from "../components/UiKit";
import {
  UserCircle,
  KeyRound,
  Users,
  Settings,
  Mail,
  Sparkles,
  Save,
  Plus,
  Edit3,
  Trash2,
  Loader2,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";

/* ============================================================================
 * 1. ADMIN PROFILE PAGE
 * ========================================================================== */
export function AccountProfilePage() {
  const { toast, refreshBootstrap } = useApp();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    username: "",
    ten: "",
    email: "",
    dienthoai: "",
    diachi: "",
    avatar: "",
  });

  useEffect(() => {
    apiFetch<{ user: Record<string, unknown> }>("/api/auth/profile")
      .then((res) => {
        const u = res.user || {};
        setForm({
          username: String(u.username || ""),
          ten: String(u.ten || ""),
          email: String(u.email || ""),
          dienthoai: String(u.dienthoai || ""),
          diachi: String(u.diachi || ""),
          avatar: String(u.avatar || ""),
        });
      })
      .catch((err) =>
        toast.error(err instanceof Error ? err.message : "Không tải được hồ sơ cá nhân")
      )
      .finally(() => setLoading(false));
  }, [toast]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch("/api/auth/profile", {
        method: "PATCH",
        json: {
          data: {
            ten: form.ten,
            email: form.email,
            dienthoai: form.dienthoai,
            diachi: form.diachi,
            avatar: form.avatar,
          },
        },
      });
      toast.success("Đã cập nhật thông tin tài khoản");
      await refreshBootstrap();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật hồ sơ thất bại");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 flex justify-center">
        <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
      </div>
    );
  }

  return (
    <form onSubmit={handleSave} className="max-w-2xl space-y-6">
      <div>
        <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
          <UserCircle className="w-3.5 h-3.5" /> Tài khoản Quản trị viên
        </p>
        <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
          Thông tin Hồ sơ Cá nhân
        </h1>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <MediaUploadField
          bucket="user"
          value={form.avatar}
          onChange={(fn) => setForm((p) => ({ ...p, avatar: fn }))}
          label="Ảnh đại diện (Bucket riêng tư bảo vệ bằng JWT)"
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Tên đăng nhập
            </label>
            <input
              type="text"
              disabled
              value={form.username}
              className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2 text-xs font-mono text-slate-500"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Họ và tên hiển thị
            </label>
            <input
              type="text"
              value={form.ten}
              onChange={(e) => setForm((p) => ({ ...p, ten: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Email</label>
            <input
              type="email"
              value={form.email}
              onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Số điện thoại
            </label>
            <input
              type="text"
              value={form.dienthoai}
              onChange={(e) => setForm((p) => ({ ...p, dienthoai: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1">Địa chỉ</label>
          <input
            type="text"
            value={form.diachi}
            onChange={(e) => setForm((p) => ({ ...p, diachi: e.target.value }))}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
          />
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Lưu hồ sơ
          </button>
        </div>
      </div>
    </form>
  );
}

/* ============================================================================
 * 2. CHANGE PASSWORD PAGE
 * ========================================================================== */
export function ChangePasswordPage() {
  const { toast, logout } = useApp();
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword.length < 12) {
      toast.error("Mật khẩu mới cần tối thiểu 12 ký tự");
      return;
    }
    if (newPassword !== confirmPassword) {
      toast.error("Mật khẩu xác nhận không khớp");
      return;
    }
    setSaving(true);
    try {
      await apiFetch("/api/auth/change-password", {
        method: "POST",
        json: { current_password: oldPassword, new_password: newPassword },
      });
      toast.success("Đã đổi mật khẩu an toàn. Vui lòng đăng nhập lại bằng mật khẩu mới.");
      await logout();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Đổi mật khẩu thất bại");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="max-w-lg space-y-6">
      <div>
        <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
          <KeyRound className="w-3.5 h-3.5" /> Bảo mật Tài khoản
        </p>
        <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">Đổi Mật khẩu</h1>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1">
            Mật khẩu hiện tại
          </label>
          <input
            type="password"
            required
            value={oldPassword}
            onChange={(e) => setOldPassword(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1">
            Mật khẩu mới (Tối thiểu 12 ký tự — Băm PBKDF2-SHA256)
          </label>
          <input
            type="password"
            required
            minLength={12}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-bold text-slate-700 mb-1">
            Nhập lại mật khẩu mới
          </label>
          <input
            type="password"
            required
            minLength={12}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {saving && <Loader2 className="w-4 h-4 animate-spin" />}
            Cập nhật mật khẩu
          </button>
        </div>
      </div>
    </form>
  );
}

/* ============================================================================
 * 3. ACCOUNTS LIST PAGE (Admin role=3 & Members)
 * ========================================================================== */
export function UsersListPage() {
  const { resource = "user" } = useParams<{ resource: string }>();
  const navigate = useNavigate();
  const { user: currentUser, toast, confirmAction } = useApp();

  const cleanRes = resource === "member" ? "member" : "user";
  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [keyword, setKeyword] = useState("");
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({
    username: "",
    ten: "",
    email: "",
    dienthoai: "",
    password: "",
    hienthi: 1,
  });
  const [saving, setSaving] = useState(false);

  const loadAccounts = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: "15",
      });
      if (keyword.trim()) qs.set("keyword", keyword.trim());
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`/api/admin/accounts/${cleanRes}?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh sách tài khoản");
    } finally {
      setLoading(false);
    }
  }, [cleanRes, page, keyword, toast]);

  useEffect(() => {
    setPage(1);
  }, [cleanRes]);

  useEffect(() => {
    void loadAccounts();
  }, [loadAccounts]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload: Record<string, unknown> = {
        data: {
          username: form.username.trim(),
          ten: form.ten.trim(),
          email: form.email.trim(),
          dienthoai: form.dienthoai.trim(),
          hienthi: form.hienthi ? 1 : 0,
        },
      };
      if (form.password.trim()) {
        payload.password = form.password.trim();
      }
      if (editingId) {
        await apiFetch(`/api/admin/accounts/${cleanRes}/${editingId}`, {
          method: "PATCH",
          json: payload,
        });
        toast.success("Đã cập nhật tài khoản");
      } else {
        await apiFetch(`/api/admin/accounts/${cleanRes}`, {
          method: "POST",
          json: payload,
        });
        toast.success("Đã tạo tài khoản mới");
      }
      setModalOpen(false);
      void loadAccounts();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu tài khoản thất bại");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number, username: string) => {
    const ok = await confirmAction({
      title: `Xóa tài khoản ${username}`,
      description: "Thao tác này không thể hoàn tác.",
      confirmLabel: "Xóa tài khoản",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/accounts/${cleanRes}/${id}`, { method: "DELETE" });
      toast.success("Đã xóa tài khoản");
      void loadAccounts();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể xóa tài khoản");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <Users className="w-3.5 h-3.5" /> Phân quyền Single-Admin (Role 3)
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            {cleanRes === "user" ? "Tài khoản Quản trị viên" : "Tài khoản Thành viên"}
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
            <button
              type="button"
              onClick={() => navigate("/accounts/user")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                cleanRes === "user" ? "bg-[#071B43] text-white" : "text-slate-600"
              }`}
            >
              Quản trị viên
            </button>
            <button
              type="button"
              onClick={() => navigate("/accounts/member")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                cleanRes === "member" ? "bg-[#071B43] text-white" : "text-slate-600"
              }`}
            >
              Khách hàng
            </button>
          </div>

          <button
            type="button"
            onClick={() => {
              setEditingId(null);
              setForm({
                username: "",
                ten: "",
                email: "",
                dienthoai: "",
                password: "",
                hienthi: 1,
              });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white"
          >
            <Plus className="w-4 h-4" /> Tạo tài khoản
          </button>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <input
          type="text"
          value={keyword}
          onChange={(e) => {
            setKeyword(e.target.value);
            setPage(1);
          }}
          placeholder="Tìm theo username hoặc họ tên..."
          className="w-full max-w-md rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs"
        />
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
              <th className="py-3.5 px-4">Username</th>
              <th className="py-3.5 px-3">Họ tên</th>
              <th className="py-3.5 px-3">Email / SĐT</th>
              <th className="py-3.5 px-3 text-center">Trạng thái</th>
              <th className="py-3.5 px-5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {loading ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-slate-400">
                  Đang tải...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-slate-400">
                  Chưa có tài khoản nào trong danh sách này.
                </td>
              </tr>
            ) : (
              items.map((row) => {
                const id = Number(row.id);
                const isSelf = cleanRes === "user" && currentUser?.id === id;
                return (
                  <tr key={id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-4 font-mono text-xs font-bold text-slate-900">
                      {String(row.username || `#${id}`)}{" "}
                      {isSelf && <Badge tone="blue">Đang đăng nhập</Badge>}
                    </td>
                    <td className="py-3.5 px-3 font-medium text-slate-800">
                      {String(row.ten || "—")}
                    </td>
                    <td className="py-3.5 px-3 text-xs text-slate-500">
                      <div>{String(row.email || "—")}</div>
                      <div>{String(row.dienthoai || "")}</div>
                    </td>
                    <td className="py-3.5 px-3 text-center">
                      <Badge tone={Number(row.hienthi ?? 1) > 0 ? "green" : "red"}>
                        {Number(row.hienthi ?? 1) > 0 ? "Hoạt động" : "Đã khóa"}
                      </Badge>
                    </td>
                    <td className="py-3.5 px-5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(id);
                            setForm({
                              username: String(row.username || ""),
                              ten: String(row.ten || ""),
                              email: String(row.email || ""),
                              dienthoai: String(row.dienthoai || ""),
                              password: "",
                              hienthi: Number(row.hienthi ?? 1),
                            });
                            setModalOpen(true);
                          }}
                          className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        {!isSelf && (
                          <button
                            type="button"
                            onClick={() =>
                              void handleDelete(id, String(row.username || `#${id}`))
                            }
                            className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
        <Pagination page={page} pageSize={15} total={total} onPageChange={setPage} />
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? `Cập nhật tài khoản #${editingId}` : "Tạo tài khoản mới"}
      >
        <form onSubmit={handleSave} className="space-y-3.5 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Tên đăng nhập <span className="text-rose-600">*</span>
              </label>
              <input
                type="text"
                required
                value={form.username}
                onChange={(e) => setForm((p) => ({ ...p, username: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Họ và tên</label>
              <input
                type="text"
                value={form.ten}
                onChange={(e) => setForm((p) => ({ ...p, ten: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-bold text-slate-700 mb-1">Email</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Điện thoại</label>
              <input
                type="text"
                value={form.dienthoai}
                onChange={(e) => setForm((p) => ({ ...p, dienthoai: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              Mật khẩu (Tối thiểu 12 ký tự {editingId ? "— Để trống nếu không đổi" : ""})
            </label>
            <input
              type="password"
              required={!editingId}
              minLength={12}
              value={form.password}
              onChange={(e) => setForm((p) => ({ ...p, password: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2"
            />
          </div>
          <div className="flex items-center justify-between pt-1">
            <span className="font-bold text-slate-700">Kích hoạt tài khoản</span>
            <Switch
              checked={form.hienthi > 0}
              onChange={(n) => setForm((p) => ({ ...p, hienthi: n ? 1 : 0 }))}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
            >
              {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Lưu tài khoản
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ============================================================================
 * 4. SYSTEM SETTINGS PAGE (Site Info, SMTP Server, AI Provider)
 * ========================================================================== */
export function SystemSettingsPage() {
  const { tab = "site" } = useParams<{ tab: string }>();
  const navigate = useNavigate();
  const { config, toast, refreshBootstrap } = useApp();

  const activeTab = tab === "smtp" || tab === "ai" ? tab : "site";

  // Site settings
  const [siteForm, setSiteForm] = useState({
    tenvi: "",
    headjs: "",
    bodyjs: "",
    analytics: "",
    mastertool: "",
    email: "",
    hotline: "",
    dienthoai: "",
    zalo: "",
    diachi: "",
    website: "",
    fanpage: "",
    toado_iframe: "",
  });
  const [savingSite, setSavingSite] = useState(false);

  // SMTP settings
  const [smtpForm, setSmtpForm] = useState({
    host: "",
    port: 587,
    security: "starttls",
    username: "",
    password: "",
    from_email: "",
    from_name: "",
    reply_to: "",
    password_hint: "",
  });
  const [savingSmtp, setSavingSmtp] = useState(false);

  // AI settings
  const [aiForm, setAiForm] = useState({
    provider: "openai",
    model: "gpt-4o-mini",
    image_model: "",
    base_url: "",
    api_key: "",
    api_key_hint: "",
  });
  const [availableModels, setAvailableModels] = useState<string[]>([]);
  const [loadingModels, setLoadingModels] = useState(false);
  const [savingAi, setSavingAi] = useState(false);

  // Load current tab data
  useEffect(() => {
    if (activeTab === "site") {
      apiFetch<{ item: Record<string, unknown> | null }>(
        "/api/content/singleton/setting"
      )
        .then((res) => {
          const it = res.item || {};
          let opts: Record<string, unknown> = {};
          if (typeof it.options === "string" && it.options) {
            try {
              opts = JSON.parse(it.options) as Record<string, unknown>;
            } catch {
              opts = {};
            }
          } else if (it.options && typeof it.options === "object") {
            opts = it.options as Record<string, unknown>;
          }
          setSiteForm({
            tenvi: String(it.tenvi || ""),
            headjs: String(it.headjs || ""),
            bodyjs: String(it.bodyjs || ""),
            analytics: String(it.analytics || ""),
            mastertool: String(it.mastertool || ""),
            email: String(opts.email || ""),
            hotline: String(opts.hotline || ""),
            dienthoai: String(opts.dienthoai || ""),
            zalo: String(opts.zalo || ""),
            diachi: String(opts.diachi || ""),
            website: String(opts.website || ""),
            fanpage: String(opts.fanpage || ""),
            toado_iframe: String(opts.toado_iframe || ""),
          });
        })
        .catch(() => {});
    } else if (activeTab === "smtp") {
      apiFetch<Record<string, unknown>>("/api/admin/smtp-settings")
        .then((res) => {
          setSmtpForm({
            host: String(res.host || ""),
            port: Number(res.port || 587),
            security: String(res.security || "starttls"),
            username: String(res.username || ""),
            password: "",
            from_email: String(res.from_email || ""),
            from_name: String(res.from_name || ""),
            reply_to: String(res.reply_to || ""),
            password_hint: String(res.password_hint || ""),
          });
        })
        .catch(() => {});
    } else if (activeTab === "ai") {
      apiFetch<Record<string, unknown>>("/api/admin/ai-settings")
        .then((res) => {
          setAiForm({
            provider: String(res.provider || "openai"),
            model: String(res.model || "gpt-4o-mini"),
            image_model: String(res.image_model || ""),
            base_url: String(res.base_url || ""),
            api_key: "",
            api_key_hint: String(res.api_key_hint || ""),
          });
        })
        .catch(() => {});
    }
  }, [activeTab]);

  const handleSaveSite = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSite(true);
    try {
      await apiFetch("/api/content/singleton/setting", {
        method: "PUT",
        json: {
          data: {
            tenvi: siteForm.tenvi,
            headjs: siteForm.headjs,
            bodyjs: siteForm.bodyjs,
            analytics: siteForm.analytics,
            mastertool: siteForm.mastertool,
            options: {
              email: siteForm.email,
              hotline: siteForm.hotline,
              dienthoai: siteForm.dienthoai,
              zalo: siteForm.zalo,
              diachi: siteForm.diachi,
              website: siteForm.website,
              fanpage: siteForm.fanpage,
              toado_iframe: siteForm.toado_iframe,
            },
          },
        },
      });
      toast.success("Đã lưu cấu hình thông tin Website");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không lưu được cấu hình Website");
    } finally {
      setSavingSite(false);
    }
  };

  const handleSaveSmtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSmtp(true);
    try {
      const payload: Record<string, unknown> = {
        host: smtpForm.host.trim(),
        port: Number(smtpForm.port || 587),
        security: smtpForm.security,
        username: smtpForm.username.trim(),
        from_email: smtpForm.from_email.trim(),
        from_name: smtpForm.from_name.trim(),
        reply_to: smtpForm.reply_to.trim(),
      };
      if (smtpForm.password.trim()) {
        payload.password = smtpForm.password.trim();
      }
      const res = await apiFetch<Record<string, unknown>>("/api/admin/smtp-settings", {
        method: "PUT",
        json: payload,
      });
      setSmtpForm((p) => ({
        ...p,
        password: "",
        password_hint: String(res.password_hint || ""),
      }));
      toast.success("Đã mã hóa và lưu cấu hình máy chủ SMTP");
      await refreshBootstrap();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu cấu hình SMTP thất bại");
    } finally {
      setSavingSmtp(false);
    }
  };

  const handleSaveAi = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingAi(true);
    try {
      const res = await apiFetch<Record<string, unknown>>("/api/admin/ai-settings", {
        method: "PUT",
        json: {
          provider: aiForm.provider,
          model: aiForm.model.trim(),
          image_model: aiForm.image_model.trim(),
          base_url: aiForm.base_url.trim(),
          api_key: aiForm.api_key.trim() || null,
        },
      });
      setAiForm((p) => ({
        ...p,
        api_key: "",
        api_key_hint: String(res.api_key_hint || ""),
      }));
      toast.success("Đã mã hóa và lưu cấu hình Nhà cung cấp AI");
      await refreshBootstrap();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu cấu hình AI thất bại");
    } finally {
      setSavingAi(false);
    }
  };

  const handleFetchModels = async () => {
    setLoadingModels(true);
    try {
      const res = await apiFetch<{ models: string[] }>("/api/ai/models");
      setAvailableModels(res.models || []);
      toast.success(`Đã tải ${res.models?.length || 0} model khả dụng`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không lấy được danh sách model");
    } finally {
      setLoadingModels(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <Settings className="w-3.5 h-3.5" /> Thiết lập Toàn hệ thống
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            Cấu hình Hệ thống
          </h1>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
          {[
            { k: "site", l: "Thông tin Website", icon: Settings },
            { k: "smtp", l: "Máy chủ Email (SMTP)", icon: Mail },
            { k: "ai", l: "Trí tuệ Nhân tạo (AI)", icon: Sparkles },
          ].map((item) => (
            <button
              key={item.k}
              type="button"
              onClick={() => navigate(`/settings/${item.k}`)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold ${
                activeTab === item.k ? "bg-[#071B43] text-white" : "text-slate-600"
              }`}
            >
              <item.icon className="w-3.5 h-3.5" />
              {item.l}
            </button>
          ))}
        </div>
      </div>

      {/* SITE SETTINGS */}
      {activeTab === "site" && (
        <form
          onSubmit={handleSaveSite}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4 text-xs"
        >
          {!config?.runtime_flags?.site_settings_write_enabled && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-amber-900">
              Cờ an toàn <code>SOTA_SITE_SETTINGS_WRITE_ENABLED</code> hiện đang khóa ghi đè trực tiếp
              bảng <code>table_setting</code> trên môi trường thử nghiệm.
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="block font-bold text-slate-700 mb-1">
                Tên công ty / Thương hiệu Website
              </label>
              <input
                type="text"
                value={siteForm.tenvi}
                onChange={(e) => setSiteForm((p) => ({ ...p, tenvi: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Email liên hệ</label>
              <input
                type="text"
                value={siteForm.email}
                onChange={(e) => setSiteForm((p) => ({ ...p, email: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Hotline</label>
              <input
                type="text"
                value={siteForm.hotline}
                onChange={(e) => setSiteForm((p) => ({ ...p, hotline: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Điện thoại</label>
              <input
                type="text"
                value={siteForm.dienthoai}
                onChange={(e) =>
                  setSiteForm((p) => ({ ...p, dienthoai: e.target.value }))
                }
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Số Zalo</label>
              <input
                type="text"
                value={siteForm.zalo}
                onChange={(e) => setSiteForm((p) => ({ ...p, zalo: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Website</label>
              <input
                type="text"
                value={siteForm.website}
                onChange={(e) => setSiteForm((p) => ({ ...p, website: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Fanpage URL</label>
              <input
                type="text"
                value={siteForm.fanpage}
                onChange={(e) => setSiteForm((p) => ({ ...p, fanpage: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block font-bold text-slate-700 mb-1">Địa chỉ trụ sở</label>
              <input
                type="text"
                value={siteForm.diachi}
                onChange={(e) => setSiteForm((p) => ({ ...p, diachi: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Mã nhúng Head JS / Analytics
              </label>
              <textarea
                rows={3}
                value={siteForm.headjs}
                onChange={(e) => setSiteForm((p) => ({ ...p, headjs: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 p-2.5 font-mono"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Mã nhúng Body JS
              </label>
              <textarea
                rows={3}
                value={siteForm.bodyjs}
                onChange={(e) => setSiteForm((p) => ({ ...p, bodyjs: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 p-2.5 font-mono"
              />
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingSite}
              className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 font-bold text-white hover:bg-blue-700"
            >
              {savingSite ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              Lưu thông tin Website
            </button>
          </div>
        </form>
      )}

      {/* SMTP SETTINGS */}
      {activeTab === "smtp" && (
        <form
          onSubmit={handleSaveSmtp}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4 text-xs"
        >
          <div className="flex items-center gap-2 text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl p-3">
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span>
              Mật khẩu SMTP được mã hóa AEAD trên máy chủ; dùng cho gửi Email hàng loạt và khôi phục mật khẩu quản trị.
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="sm:col-span-2">
              <label className="block font-bold text-slate-700 mb-1">SMTP Host</label>
              <input
                type="text"
                value={smtpForm.host}
                onChange={(e) => setSmtpForm((p) => ({ ...p, host: e.target.value }))}
                placeholder="smtp.gmail.com"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Cổng (Port)</label>
              <input
                type="number"
                value={smtpForm.port}
                onChange={(e) =>
                  setSmtpForm((p) => ({ ...p, port: Number(e.target.value || 587) }))
                }
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block font-bold text-slate-700 mb-1">Bảo mật TLS/SSL</label>
              <select
                value={smtpForm.security}
                onChange={(e) => setSmtpForm((p) => ({ ...p, security: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-semibold"
              >
                <option value="starttls">STARTTLS (587)</option>
                <option value="ssl">SSL/TLS (465)</option>
                <option value="none">Không mã hóa</option>
              </select>
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Tài khoản SMTP</label>
              <input
                type="text"
                value={smtpForm.username}
                onChange={(e) => setSmtpForm((p) => ({ ...p, username: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Mật khẩu ứng dụng{" "}
                {smtpForm.password_hint ? `(Đã lưu: ${smtpForm.password_hint})` : ""}
              </label>
              <input
                type="password"
                value={smtpForm.password}
                onChange={(e) => setSmtpForm((p) => ({ ...p, password: e.target.value }))}
                placeholder="Để trống nếu giữ nguyên"
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block font-bold text-slate-700 mb-1">Email người gửi (From)</label>
              <input
                type="email"
                value={smtpForm.from_email}
                onChange={(e) =>
                  setSmtpForm((p) => ({ ...p, from_email: e.target.value }))
                }
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Tên hiển thị người gửi</label>
              <input
                type="text"
                value={smtpForm.from_name}
                onChange={(e) =>
                  setSmtpForm((p) => ({ ...p, from_name: e.target.value }))
                }
                placeholder="Công ty Cổ phần TITKUL"
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Email nhận phản hồi (Reply-To)</label>
              <input
                type="email"
                value={smtpForm.reply_to}
                onChange={(e) => setSmtpForm((p) => ({ ...p, reply_to: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingSmtp}
              className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 font-bold text-white hover:bg-blue-700"
            >
              {savingSmtp ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              Lưu cấu hình SMTP
            </button>
          </div>
        </form>
      )}

      {/* AI PROVIDER SETTINGS */}
      {activeTab === "ai" && (
        <form
          onSubmit={handleSaveAi}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4 text-xs"
        >
          <div className="flex items-center gap-2 text-blue-900 bg-blue-50 border border-blue-200 rounded-xl p-3">
            <Sparkles className="w-4 h-4 text-[#1267CC] shrink-0" />
            <span>
              Dùng chung cho Trợ lý viết bài SEO trong trình soạn thảo và AI Gợi ý nội dung / Sinh ảnh trong Studio Mạng xã hội.
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Nhà cung cấp AI (Provider)
              </label>
              <select
                value={aiForm.provider}
                onChange={(e) => setAiForm((p) => ({ ...p, provider: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-bold"
              >
                <option value="openai">OpenAI (ChatGPT / GPT-Image / DALL·E)</option>
                <option value="google">Google Gemini (Gemini / Imagen)</option>
                <option value="anthropic">Anthropic Claude</option>
                <option value="openai_compatible">OpenAI-Compatible Custom HTTPS Endpoint</option>
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="font-bold text-slate-700">Model Viết bài (Text Model)</label>
                <button
                  type="button"
                  disabled={loadingModels}
                  onClick={() => void handleFetchModels()}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#1267CC] hover:underline"
                >
                  <RefreshCw className={`w-3 h-3 ${loadingModels ? "animate-spin" : ""}`} />
                  Lấy danh sách Model
                </button>
              </div>
              <input
                type="text"
                list="ai-models-list"
                required
                value={aiForm.model}
                onChange={(e) => setAiForm((p) => ({ ...p, model: e.target.value }))}
                placeholder="gpt-4o-mini hoặc gemini-2.5-flash"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
              />
              <datalist id="ai-models-list">
                {availableModels.map((m) => (
                  <option key={m} value={m} />
                ))}
              </datalist>
            </div>

            <div className="sm:col-span-2">
              <label className="block font-bold text-slate-700 mb-1">
                Model Tạo ảnh (Image Model — để trống sẽ tự động chọn model tạo ảnh mới nhất như <code>gpt-image-2</code>)
              </label>
              <input
                type="text"
                list="ai-image-models-list"
                value={aiForm.image_model}
                onChange={(e) => setAiForm((p) => ({ ...p, image_model: e.target.value }))}
                placeholder="Tự động nhận diện (VD: gpt-image-2, imagen-3.0-generate-002...)"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
              />
              <datalist id="ai-image-models-list">
                {availableModels
                  .filter((m) => /image|dall-e|imagen/i.test(m))
                  .map((m) => (
                    <option key={m} value={m} />
                  ))}
              </datalist>
            </div>
          </div>

          {aiForm.provider === "openai_compatible" && (
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Custom Base URL (Bắt buộc HTTPS công khai — Chống SSRF)
              </label>
              <input
                type="url"
                value={aiForm.base_url}
                onChange={(e) => setAiForm((p) => ({ ...p, base_url: e.target.value }))}
                placeholder="https://api.example.com/v1"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
              />
            </div>
          )}

          <div>
            <label className="block font-bold text-slate-700 mb-1">
              API Key{" "}
              {aiForm.api_key_hint ? `(Đang lưu mã hóa: ${aiForm.api_key_hint})` : ""}
            </label>
            <input
              type="password"
              value={aiForm.api_key}
              onChange={(e) => setAiForm((p) => ({ ...p, api_key: e.target.value }))}
              placeholder="Nhập API Key mới (hoặc để trống nếu giữ nguyên khóa hiện tại)"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
            />
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingAi}
              className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 font-bold text-white hover:bg-blue-700"
            >
              {savingAi ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              Lưu cấu hình AI
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
