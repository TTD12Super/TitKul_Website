import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useApp } from "../context/AppContext";
import { apiFetch, downloadAuthenticatedFile } from "../lib/api";
import type { SidebarNode } from "../lib/types";
import { PlatformBrandLogo, type SocialBrandPlatform } from "./SocialBrandIcons";
import {
  LayoutDashboard,
  Package,
  Newspaper,
  FileText,
  Image as ImageIcon,
  Mail,
  ShoppingBag,
  Share2,
  BellRing,
  Settings,
  Users,
  MapPin,
  Search,
  ChevronDown,
  ChevronRight,
  Menu,
  X,
  LogOut,
  RefreshCw,
  Globe,
  HardDrive,
  Bell,
  UserCircle,
  Sparkles,
  Layers,
  ClipboardList,
  KeyRound,
  PanelLeftClose,
  PanelLeftOpen,
  BarChart3,
} from "lucide-react";

export function routeForSidebarNode(node: SidebarNode): string {
  switch (node.module) {
    case "dashboard":
      return "/";
    case "product":
      return `/content/product/${node.type || "san-pham"}`;
    case "news":
      return `/content/news/${node.type || "tin-tuc"}`;
    case "product_list":
    case "product_cat":
    case "product_item":
    case "product_sub":
    case "news_list":
    case "news_cat":
    case "news_item":
    case "news_sub":
      return `/catalog/${node.module}/${node.type || "san-pham"}`;
    case "product_import":
    case "product_export":
      return `/content/product/${node.type || "san-pham"}?excel=${node.module}`;
    case "static":
      return `/singleton/static/${node.type || "gioi-thieu"}`;
    case "seopage":
      return `/singleton/seopage/${node.type || "gioi-thieu"}`;
    case "photo_static":
      return `/photos/static/${node.type || "logo"}`;
    case "photo_multi":
      return `/photos/multi/${node.type || "slider"}`;
    case "newsletter":
      return `/inbox/newsletter/${node.type || "newsletter"}`;
    case "contact":
      return `/inbox/contact/${node.type || "contact"}`;
    case "orders":
      return "/orders";
    case "places":
      return `/places/${node.type || "city"}`;
    case "onesignal":
      return "/onesignal";
    case "social":
      return `/social/${node.type || "multi"}`;
    case "social_monitor":
      return "/social-monitor";
    case "profile":
      return "/account/profile";
    case "change_password":
      return "/account/password";
    case "users":
      return `/accounts/${node.type || "user"}`;
    case "setting":
      return "/settings/site";
    case "smtp":
      return "/settings/smtp";
    case "ai":
      return "/settings/ai";
    default:
      return "/";
  }
}

function iconForModule(mod: string) {
  switch (mod) {
    case "dashboard":
      return LayoutDashboard;
    case "product":
      return Package;
    case "news":
      return Newspaper;
    case "static":
    case "seopage":
      return FileText;
    case "photo":
    case "photo_static":
    case "photo_multi":
    case "group":
      return ImageIcon;
    case "inbox":
    case "newsletter":
    case "contact":
      return Mail;
    case "orders":
      return ShoppingBag;
    case "social":
      return Share2;
    case "social_monitor":
      return BarChart3;
    case "onesignal":
      return BellRing;
    case "places":
      return MapPin;
    case "users":
      return Users;
    case "system":
      return Settings;
    default:
      return Sparkles;
  }
}

export function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user, config, notifications, logout, toast } = useApp();
  const location = useLocation();
  const navigate = useNavigate();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem("sota_admin_sidebar_collapsed") === "1";
    } catch {
      return false;
    }
  });
  const toggleDesktopSidebar = useCallback(() => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem("sota_admin_sidebar_collapsed", next ? "1" : "0");
      } catch {
        // ignore storage restrictions
      }
      window.requestAnimationFrame(() => {
        window.dispatchEvent(new Event("resize"));
      });
      return next;
    });
  }, []);
  const [navQuery, setNavQuery] = useState("");
  const [expandedGroups, setExpandedGroups] = useState<Record<string, boolean>>({
    "group:noi-dung-trang-chu": true,
    "product:san-pham": true,
    social: true,
    inbox: true,
  });
  const [notifOpen, setNotifOpen] = useState(false);
  const [clearingCache, setClearingCache] = useState(false);

  const sidebarItems = useMemo(() => {
    const raw = config?.sidebar || [];
    const q = navQuery.trim().toLowerCase();
    if (!q) return raw;
    return raw
      .map((item) => {
        if (item.kind === "link") {
          return item.label.toLowerCase().includes(q) ? item : null;
        }
        const matchedChildren = (item.children || []).filter((ch) =>
          ch.label.toLowerCase().includes(q)
        );
        if (item.label.toLowerCase().includes(q) || matchedChildren.length > 0) {
          return {
            ...item,
            children: matchedChildren.length > 0 ? matchedChildren : item.children,
          };
        }
        return null;
      })
      .filter(Boolean) as SidebarNode[];
  }, [config?.sidebar, navQuery]);

  const handleClearCache = async () => {
    setClearingCache(true);
    try {
      const res = await apiFetch<{ removed: number }>("/api/admin/cache/clear", {
        method: "POST",
      });
      toast.success(`Đã dọn sạch bộ nhớ đệm (${res.removed} tệp cache/thumb)`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được cache");
    } finally {
      setClearingCache(false);
    }
  };

  const handleRebuildSitemap = async () => {
    try {
      const res = await apiFetch<{ bytes: number }>("/api/admin/sitemap", {
        method: "POST",
      });
      toast.success(`Đã cập nhật sitemap.xml (${res.bytes} bytes)`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tạo được sitemap.xml");
    }
  };

  const badgeCountForNode = (node: SidebarNode): number => {
    if (!notifications) return 0;
    if (node.module === "contact") return notifications.contact || 0;
    if (node.module === "newsletter" && node.type) {
      return notifications.newsletter?.[node.type] || 0;
    }
    if (node.module === "orders") return notifications.order || 0;
    return 0;
  };

  const isPathActive = useCallback(
    (targetRoute: string) => {
      const [cleanTarget, queryPart] = targetRoute.split("?");
      if (queryPart) {
        return (
          location.pathname === cleanTarget &&
          location.search.replace(/^\?/, "") === queryPart
        );
      }
      if (cleanTarget === "/") return location.pathname === "/";
      return (
        location.pathname === cleanTarget ||
        location.pathname.startsWith(`${cleanTarget}/`)
      );
    },
    [location.pathname, location.search]
  );

  // Auto-expand the parent group when navigating to a new route, while still letting
  // the user freely collapse/expand that parent group while staying on the active child!
  useEffect(() => {
    const raw = config?.sidebar || [];
    const activeGroupKeys: string[] = [];
    for (const node of raw) {
      if (node.kind === "link") continue;
      const children = node.children || [];
      if (children.some((ch) => isPathActive(routeForSidebarNode(ch)))) {
        activeGroupKeys.push(node.key);
      }
    }
    if (activeGroupKeys.length > 0) {
      setExpandedGroups((prev) => {
        let changed = false;
        const next = { ...prev };
        for (const k of activeGroupKeys) {
          if (!next[k]) {
            next[k] = true;
            changed = true;
          }
        }
        return changed ? next : prev;
      });
    }
  }, [config?.sidebar, isPathActive]);

  const renderSidebarContent = () => (
    <div className="flex h-full flex-col bg-gradient-to-b from-[#0077E6] via-[#0284C7] to-[#0369A1] text-white shadow-lg">
      {/* Official TITKUL Brand Header */}
      <div className="flex items-center justify-between bg-white border-b border-sky-100 px-4 py-3.5">
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5 group"
        >
          <img
            src="./titkul-logo.png"
            alt="TITKUL"
            className="h-9 w-auto object-contain"
          />
          <span className="rounded-md bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wide text-white shadow-2xs">
            Admin
          </span>
        </Link>
        <button
          type="button"
          onClick={toggleDesktopSidebar}
          title="Đóng thanh menu bên trái để mở rộng khung soạn nội dung"
          aria-label="Đóng thanh menu bên trái"
          className="hidden lg:inline-flex items-center justify-center rounded-lg border border-sky-100 bg-sky-50/80 p-1.5 text-[#0284C7] hover:bg-sky-100 hover:text-[#0369A1] transition"
        >
          <PanelLeftClose className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Đóng menu di động"
          className="lg:hidden rounded-lg p-1 text-slate-400 hover:text-slate-700"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Quick Filter */}
      <div className="px-3.5 pt-3.5 pb-2">
        <div className="relative">
          <Search className="w-4 h-4 text-sky-100 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={navQuery}
            onChange={(e) => setNavQuery(e.target.value)}
            placeholder="Tìm phân hệ..."
            className="w-full rounded-xl bg-white/15 border border-white/25 pl-9 pr-3 py-2 text-xs text-white placeholder:text-sky-100/85 focus:bg-white/22 focus:border-white focus:outline-none"
          />
        </div>
      </div>

      {/* Navigation Tree */}
      <nav className="flex-1 overflow-y-auto px-3 py-2 space-y-1">
        {sidebarItems.map((item) => {
          const Icon = iconForModule(item.module);
          if (item.kind === "link") {
            const to = routeForSidebarNode(item);
            const active = isPathActive(to);
            const count = badgeCountForNode(item);
            return (
              <Link
                key={item.key}
                to={to}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                  active
                    ? "bg-white text-[#0284C7] shadow-sm"
                    : "text-white/95 hover:bg-white/15 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </span>
                {count > 0 && (
                  <span className="rounded-full bg-[#ED3447] px-2 py-0.5 text-[11px] font-bold text-white shadow-2xs">
                    {count}
                  </span>
                )}
              </Link>
            );
          }

          const children = item.children || [];
          const hasActiveChild = children.some((ch) => isPathActive(routeForSidebarNode(ch)));
          const isOpen =
            Boolean(navQuery.trim()) ||
            (item.key in expandedGroups ? Boolean(expandedGroups[item.key]) : hasActiveChild);
          const groupUnread = children.reduce((acc, ch) => acc + badgeCountForNode(ch), 0);

          return (
            <div key={item.key} className="space-y-0.5">
              <button
                type="button"
                onClick={() =>
                  setExpandedGroups((prev) => ({ ...prev, [item.key]: !isOpen }))
                }
                className={`w-full flex items-center justify-between rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                  hasActiveChild
                    ? "bg-white/18 text-white"
                    : "text-white/95 hover:bg-white/12 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <Icon className="w-4 h-4 shrink-0 text-sky-100" />
                  <span className="truncate">{item.label}</span>
                </span>
                <span className="flex items-center gap-1.5">
                  {groupUnread > 0 && (
                    <span className="rounded-full bg-[#ED3447] px-1.5 py-0.5 text-[10px] font-bold text-white">
                      {groupUnread}
                    </span>
                  )}
                  {isOpen ? (
                    <ChevronDown className="w-4 h-4 text-sky-100" />
                  ) : (
                    <ChevronRight className="w-4 h-4 text-sky-100" />
                  )}
                </span>
              </button>

              {isOpen && (
                <div className="ml-4 border-l border-white/25 pl-2.5 space-y-0.5 py-0.5">
                  {children.map((child) => {
                    const to = routeForSidebarNode(child);
                    const active = isPathActive(to);
                    const count = badgeCountForNode(child);
                    const isSocialBrand =
                      child.module === "social" &&
                      (child.type === "zalo_oa" ||
                        child.type === "zalo_personal" ||
                        child.type === "facebook_page" ||
                        child.type === "tiktok");
                    return (
                      <Link
                        key={child.key}
                        to={to}
                        onClick={() => setMobileOpen(false)}
                        className={`flex items-center justify-between rounded-lg px-3 py-2 text-xs font-medium transition ${
                          active
                            ? "bg-white text-[#0284C7] font-extrabold shadow-xs"
                            : "text-sky-50/95 hover:bg-white/15 hover:text-white"
                        }`}
                      >
                        <span className="flex items-center gap-2 truncate">
                          {isSocialBrand && (
                            <PlatformBrandLogo
                              platform={child.type as SocialBrandPlatform}
                              size={18}
                            />
                          )}
                          {child.module === "social" && child.type === "multi" && (
                            <Layers
                              className={`w-4 h-4 shrink-0 ${
                                active ? "text-[#0284C7]" : "text-sky-100"
                              }`}
                            />
                          )}
                          {child.module === "social" && child.type === "publications" && (
                            <ClipboardList
                              className={`w-4 h-4 shrink-0 ${
                                active ? "text-[#0284C7]" : "text-sky-100"
                              }`}
                            />
                          )}
                          {child.module === "social" && child.type === "config" && (
                            <KeyRound
                              className={`w-4 h-4 shrink-0 ${
                                active ? "text-[#0284C7]" : "text-sky-100"
                              }`}
                            />
                          )}
                          <span className="truncate">{child.label}</span>
                        </span>
                        {count > 0 && (
                          <span className="rounded-full bg-[#ED3447] px-1.5 py-0.5 text-[10px] font-bold text-white">
                            {count}
                          </span>
                        )}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}

        {/* Dedicated Media & Watermark shortcut */}
        <div className="pt-2 mt-2 border-t border-white/20">
          <Link
            to="/media"
            onClick={() => setMobileOpen(false)}
            className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              isPathActive("/media")
                ? "bg-white text-[#0284C7] shadow-sm"
                : "text-white/95 hover:bg-white/15 hover:text-white"
            }`}
          >
            <HardDrive className="w-4 h-4" />
            <span>Kho Media & Watermark</span>
          </Link>
        </div>
      </nav>

      {/* Bottom User Card */}
      <div className="border-t border-white/20 p-3">
        <div className="flex items-center justify-between gap-2 rounded-xl bg-white/15 px-3 py-2">
          <Link
            to="/account/profile"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2 min-w-0"
          >
            <UserCircle className="w-6 h-6 text-white shrink-0" />
            <p className="text-xs font-bold text-white truncate">{user?.username}</p>
          </Link>
          <button
            type="button"
            onClick={() => void logout()}
            title="Đăng xuất"
            className="rounded-lg p-1.5 text-white/90 hover:bg-white/20 hover:text-white"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F0F7FF]">
      {/* Desktop Sidebar (collapsible to maximize editor workspace) */}
      {!sidebarCollapsed && (
        <aside className="hidden lg:block w-68 shrink-0 sticky top-0 h-screen">
          {renderSidebarContent()}
        </aside>
      )}

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-72 max-w-[85vw] h-full">{renderSidebarContent()}</div>
        </div>
      )}

      {/* Main Content Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex h-15 items-center justify-between gap-4 border-b border-sky-100 bg-white/95 px-4 sm:px-6 backdrop-blur-md">
          <div className="flex items-center gap-3">
            {/* Mobile Hamburger */}
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Mở menu di động"
              className="lg:hidden rounded-xl border border-sky-200 p-2 text-[#0284C7] hover:bg-sky-50"
            >
              <Menu className="w-5 h-5" />
            </button>

            {/* Desktop Sidebar Collapse / Expand Toggle */}
            <button
              type="button"
              onClick={toggleDesktopSidebar}
              title={
                sidebarCollapsed
                  ? "Mở lại thanh menu điều hướng bên trái"
                  : "Đóng thanh menu bên trái để mở rộng khung soạn nội dung"
              }
              aria-label={sidebarCollapsed ? "Mở thanh menu bên trái" : "Đóng thanh menu bên trái"}
              aria-expanded={!sidebarCollapsed}
              className={`hidden lg:inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                sidebarCollapsed
                  ? "border-sky-200 bg-sky-50 text-[#0284C7] shadow-2xs hover:bg-sky-100"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {sidebarCollapsed ? (
                <>
                  <PanelLeftOpen className="w-4 h-4 text-[#0284C7]" />
                  <span>Mở menu</span>
                </>
              ) : (
                <>
                  <PanelLeftClose className="w-4 h-4 text-[#0284C7]" />
                  <span>Đóng menu</span>
                </>
              )}
            </button>

            <img
              src="./titkul-logo.png"
              alt="TITKUL"
              className={`h-7 w-auto object-contain ${
                sidebarCollapsed ? "block" : "lg:hidden"
              }`}
            />
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleRebuildSitemap()}
              onDoubleClick={() =>
                void downloadAuthenticatedFile("/api/admin/sitemap.xml", "sitemap.xml")
              }
              title="Cập nhật Sitemap XML"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Globe className="w-3.5 h-3.5 text-[#1267CC]" />
              <span className="hidden md:inline">Cập nhật Sitemap</span>
            </button>

            <button
              type="button"
              disabled={clearingCache}
              onClick={() => void handleClearCache()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-amber-600 ${clearingCache ? "animate-spin" : ""}`} />
              <span className="hidden md:inline">Xóa Cache</span>
            </button>

            {/* Notifications Popover */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative rounded-xl border border-slate-200 bg-white p-2 text-slate-700 hover:bg-slate-50"
              >
                <Bell className="w-4 h-4" />
                {(notifications?.total || 0) > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#ED3447] px-1 text-[10px] font-bold text-white">
                    {notifications?.total}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-2xl border border-slate-200 bg-white p-3 shadow-xl z-40">
                  <div className="flex items-center justify-between pb-2 mb-2 border-b border-slate-100">
                    <span className="text-xs font-bold text-slate-900">Thông báo chờ xử lý</span>
                    <span className="text-[11px] font-semibold text-[#1267CC]">
                      Tổng: {notifications?.total || 0}
                    </span>
                  </div>
                  <div className="space-y-1 text-xs">
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/inbox/newsletter/dang-ky-tu-van");
                      }}
                      className="w-full flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50 text-slate-700"
                    >
                      <span>Đăng ký tư vấn mới</span>
                      <strong>{notifications?.newsletter?.["dang-ky-tu-van"] || 0}</strong>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/inbox/newsletter/dang-ky-tap-huan");
                      }}
                      className="w-full flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50 text-slate-700"
                    >
                      <span>Đăng ký tập huấn mới</span>
                      <strong>{notifications?.newsletter?.["dang-ky-tap-huan"] || 0}</strong>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/inbox/contact/contact");
                      }}
                      className="w-full flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50 text-slate-700"
                    >
                      <span>Liên hệ chưa đọc</span>
                      <strong>{notifications?.contact || 0}</strong>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setNotifOpen(false);
                        navigate("/orders");
                      }}
                      className="w-full flex items-center justify-between rounded-lg px-2.5 py-2 hover:bg-slate-50 text-slate-700"
                    >
                      <span>Đơn hàng mới</span>
                      <strong>{notifications?.order || 0}</strong>
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main
          className={`flex-1 p-4 sm:p-6 lg:p-8 w-full mx-auto ${
            sidebarCollapsed ? "max-w-[1840px]" : "max-w-[1440px]"
          }`}
        >
          {children}
        </main>
      </div>
    </div>
  );
}
