import React from "react";
import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider, useApp } from "./context/AppContext";
import { AdminLayout } from "./components/AdminLayout";
import { LoginPage } from "./pages/LoginPage";
import { DashboardPage } from "./pages/DashboardPage";
import {
  CatalogManagerPage,
  ContentEditorPage,
  ContentListPage,
} from "./pages/ContentModulePages";
import {
  PhotoMultiPage,
  PhotoStaticPage,
  SingletonPage,
} from "./pages/SingletonAndPhotoPages";
import { SocialStudioPage } from "./pages/SocialStudioPage";
import { SocialActivityMonitorPage } from "./pages/SocialActivityMonitorPage";
import { InboxPage } from "./pages/InboxPage";
import {
  OneSignalPage,
  OrdersPage,
  PlacesPage,
} from "./pages/OperationsPages";
import { MediaLibraryPage } from "./pages/MediaLibraryPage";
import {
  AccountProfilePage,
  ChangePasswordPage,
  SystemSettingsPage,
  UsersListPage,
} from "./pages/AccountsAndSettingsPages";
import { Loader2 } from "lucide-react";

function AppRoutes() {
  const { user, loadingAuth } = useApp();

  if (loadingAuth) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-gradient-to-br from-[#0284C7] to-[#38BDF8] text-white">
        <Loader2 className="w-8 h-8 animate-spin text-white mb-3" />
        <p className="text-sm font-semibold text-sky-50">
          Đang tải Hệ thống Quản trị TITKUL...
        </p>
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <AdminLayout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />

        {/* Dynamic CMS Content & Hierarchical Catalogs */}
        <Route path="/content/:resource/:type" element={<ContentListPage />} />
        <Route path="/content/:resource/:type/new" element={<ContentEditorPage />} />
        <Route path="/content/:resource/:type/:id" element={<ContentEditorPage />} />
        <Route path="/catalog/:catalogResource/:type" element={<CatalogManagerPage />} />

        {/* Singleton Static & SEO Pages */}
        <Route path="/singleton/:resource/:type" element={<SingletonPage />} />

        {/* Static & Multi Photos */}
        <Route path="/photos/static/:type" element={<PhotoStaticPage />} />
        <Route path="/photos/multi/:type" element={<PhotoMultiPage />} />

        {/* 7-View Social Publishing System + Dedicated Social Activity Monitor */}
        <Route path="/social-monitor" element={<SocialActivityMonitorPage />} />
        <Route path="/social" element={<Navigate to="/social/multi" replace />} />
        <Route path="/social/posts" element={<Navigate to="/social/publications" replace />} />
        <Route path="/social/accounts" element={<Navigate to="/social/config" replace />} />
        <Route path="/social/:platform" element={<SocialStudioPage />} />

        {/* Inbox & Batch Email */}
        <Route path="/inbox/:resource/:type" element={<InboxPage />} />

        {/* E-commerce Orders, Places, OneSignal */}
        <Route path="/orders" element={<OrdersPage />} />
        <Route path="/places/:level" element={<PlacesPage />} />
        <Route path="/onesignal" element={<OneSignalPage />} />

        {/* Media Library, Watermark Studio & elFinder */}
        <Route path="/media" element={<MediaLibraryPage />} />

        {/* Accounts & System Settings */}
        <Route path="/account/profile" element={<AccountProfilePage />} />
        <Route path="/account/password" element={<ChangePasswordPage />} />
        <Route path="/accounts/:resource" element={<UsersListPage />} />
        <Route path="/settings/:tab" element={<SystemSettingsPage />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AdminLayout>
  );
}

export default function App() {
  return (
    <AppProvider>
      <HashRouter>
        <AppRoutes />
      </HashRouter>
    </AppProvider>
  );
}
