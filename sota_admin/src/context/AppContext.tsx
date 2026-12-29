import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiFetch, clearStoredToken, getStoredToken, setStoredToken } from "../lib/api";
import type { AdminUser, ModuleConfigPayload, NotificationCounts } from "../lib/types";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

interface ToastItem {
  id: number;
  kind: "success" | "error" | "info";
  message: string;
}

interface ConfirmDialogState {
  title: string;
  description: string;
  confirmLabel?: string;
  danger?: boolean;
  resolve: (confirmed: boolean) => void;
}

interface AppContextValue {
  user: AdminUser | null;
  config: ModuleConfigPayload | null;
  notifications: NotificationCounts | null;
  loadingAuth: boolean;
  loginSuccess: (token: string, user: AdminUser, remember: boolean) => Promise<void>;
  logout: () => Promise<void>;
  refreshBootstrap: () => Promise<void>;
  refreshNotifications: () => Promise<void>;
  toast: {
    success: (msg: string) => void;
    error: (msg: string) => void;
    info: (msg: string) => void;
  };
  confirmAction: (opts: {
    title: string;
    description: string;
    confirmLabel?: string;
    danger?: boolean;
  }) => Promise<boolean>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AdminUser | null>(null);
  const [config, setConfig] = useState<ModuleConfigPayload | null>(null);
  const [notifications, setNotifications] = useState<NotificationCounts | null>(null);
  const [loadingAuth, setLoadingAuth] = useState(true);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [confirmState, setConfirmState] = useState<ConfirmDialogState | null>(null);

  const removeToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const pushToast = useCallback(
    (kind: ToastItem["kind"], message: string) => {
      const id = Date.now() + Math.floor(Math.random() * 1000);
      setToasts((prev) => [...prev.slice(-4), { id, kind, message }]);
      setTimeout(() => {
        removeToast(id);
      }, 4500);
    },
    [removeToast]
  );

  const toast = useMemo(
    () => ({
      success: (msg: string) => pushToast("success", msg),
      error: (msg: string) => pushToast("error", msg),
      info: (msg: string) => pushToast("info", msg),
    }),
    [pushToast]
  );

  const confirmAction = useCallback(
    (opts: { title: string; description: string; confirmLabel?: string; danger?: boolean }) =>
      new Promise<boolean>((resolve) => {
        setConfirmState({ ...opts, resolve });
      }),
    []
  );

  const refreshNotifications = useCallback(async () => {
    if (!getStoredToken()) return;
    try {
      const counts = await apiFetch<NotificationCounts>("/api/admin/notifications", {
        skipAuthRedirect: true,
      });
      setNotifications(counts);
    } catch {
      // non-fatal background refresh
    }
  }, []);

  const refreshBootstrap = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setConfig(null);
      setNotifications(null);
      setLoadingAuth(false);
      return;
    }
    try {
      const [meRes, cfgRes, notifRes] = await Promise.all([
        apiFetch<{ user: AdminUser }>("/api/auth/me", { skipAuthRedirect: true }),
        apiFetch<ModuleConfigPayload>("/api/admin/module-config", { skipAuthRedirect: true }),
        apiFetch<NotificationCounts>("/api/admin/notifications", { skipAuthRedirect: true }).catch(
          () => null
        ),
      ]);
      setUser(meRes.user);
      setConfig(cfgRes);
      if (notifRes) setNotifications(notifRes);
    } catch {
      clearStoredToken();
      setUser(null);
      setConfig(null);
      setNotifications(null);
    } finally {
      setLoadingAuth(false);
    }
  }, []);

  useEffect(() => {
    void refreshBootstrap();
  }, [refreshBootstrap]);

  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      setConfig(null);
      setNotifications(null);
    };
    window.addEventListener("sota:unauthorized", onUnauthorized);
    return () => window.removeEventListener("sota:unauthorized", onUnauthorized);
  }, []);

  const loginSuccess = useCallback(
    async (token: string, loggedUser: AdminUser, remember: boolean) => {
      setStoredToken(token, remember);
      setUser(loggedUser);
      setLoadingAuth(true);
      await refreshBootstrap();
    },
    [refreshBootstrap]
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST", skipAuthRedirect: true });
    } catch {
      // ignore logout network errors
    } finally {
      clearStoredToken();
      setUser(null);
      setConfig(null);
      setNotifications(null);
    }
  }, []);

  const contextValue = useMemo<AppContextValue>(
    () => ({
      user,
      config,
      notifications,
      loadingAuth,
      loginSuccess,
      logout,
      refreshBootstrap,
      refreshNotifications,
      toast,
      confirmAction,
    }),
    [
      user,
      config,
      notifications,
      loadingAuth,
      loginSuccess,
      logout,
      refreshBootstrap,
      refreshNotifications,
      toast,
      confirmAction,
    ]
  );

  return (
    <AppContext.Provider value={contextValue}>
      {children}

      {/* Toast Stack */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-md w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((item) => (
          <div
            key={item.id}
            className={`pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 shadow-lg backdrop-blur-md transition-all ${
              item.kind === "success"
                ? "bg-emerald-50/95 border-emerald-200 text-emerald-950"
                : item.kind === "error"
                ? "bg-rose-50/95 border-rose-200 text-rose-950"
                : "bg-sky-50/95 border-sky-200 text-sky-950"
            }`}
          >
            {item.kind === "success" ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
            ) : item.kind === "error" ? (
              <AlertCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
            ) : (
              <Info className="w-5 h-5 text-sky-600 shrink-0 mt-0.5" />
            )}
            <p className="text-sm font-medium leading-snug flex-1">{item.message}</p>
            <button
              type="button"
              onClick={() => removeToast(item.id)}
              className="text-slate-400 hover:text-slate-700"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>

      {/* Confirmation Dialog */}
      {confirmState && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl border border-slate-200 shadow-2xl max-w-md w-full p-6">
            <h3 className="text-lg font-bold text-slate-900">{confirmState.title}</h3>
            <p className="mt-2 text-sm text-slate-600 leading-relaxed">{confirmState.description}</p>
            <div className="mt-6 flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={() => {
                  const r = confirmState.resolve;
                  setConfirmState(null);
                  r(false);
                }}
                className="px-4 py-2 rounded-lg border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Hủy bỏ
              </button>
              <button
                type="button"
                onClick={() => {
                  const r = confirmState.resolve;
                  setConfirmState(null);
                  r(true);
                }}
                className={`px-4 py-2 rounded-lg text-sm font-semibold text-white shadow-xs ${
                  confirmState.danger
                    ? "bg-[#ED3447] hover:bg-rose-700"
                    : "bg-[#1267CC] hover:bg-blue-700"
                }`}
              >
                {confirmState.confirmLabel || "Xác nhận"}
              </button>
            </div>
          </div>
        </div>
      )}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
