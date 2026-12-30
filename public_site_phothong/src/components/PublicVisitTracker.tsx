"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { trackPublicVisit } from "@/lib/publicApi";

const SESSION_STORAGE_KEY = "titkul_visit_sid";
const ROUTE_PING_MIN_INTERVAL_MS = 60_000;
const ONLINE_HEARTBEAT_INTERVAL_MS = 240_000;
const VALID_SESSION_RE = /^[a-f0-9]{32}$/;

function readStoredSessionId(): string {
  try {
    const value = window.sessionStorage.getItem(SESSION_STORAGE_KEY) ?? "";
    return VALID_SESSION_RE.test(value) ? value : "";
  } catch {
    return "";
  }
}

function saveStoredSessionId(sessionId?: string): void {
  if (!sessionId || !VALID_SESSION_RE.test(sessionId)) return;
  try {
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, sessionId);
  } catch {
    // Ignore storage quota or private-mode restrictions; HttpOnly cookie still tracks session.
  }
}

export function PublicVisitTracker() {
  const pathname = usePathname();
  const lastSentAtRef = useRef<number>(0);
  const inFlightRef = useRef<boolean>(false);

  useEffect(() => {
    const now = Date.now();
    if (inFlightRef.current || now - lastSentAtRef.current < ROUTE_PING_MIN_INTERVAL_MS) {
      return;
    }
    inFlightRef.current = true;
    lastSentAtRef.current = now;
    const storedSid = readStoredSessionId();
    void trackPublicVisit({
      session_id: storedSid || undefined,
      path: pathname || "/",
    }).then((res) => {
      if (res?.session_id) saveStoredSessionId(res.session_id);
    }).finally(() => {
      inFlightRef.current = false;
    });
  }, [pathname]);

  useEffect(() => {
    function sendHeartbeatIfVisible(minElapsedMs: number) {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") {
        return;
      }
      const now = Date.now();
      if (inFlightRef.current || now - lastSentAtRef.current < minElapsedMs) {
        return;
      }
      inFlightRef.current = true;
      lastSentAtRef.current = now;
      const storedSid = readStoredSessionId();
      void trackPublicVisit({
        session_id: storedSid || undefined,
        path: window.location.pathname || "/",
      }).then((res) => {
        if (res?.session_id) saveStoredSessionId(res.session_id);
      }).finally(() => {
        inFlightRef.current = false;
      });
    }

    const timer = window.setInterval(() => {
      sendHeartbeatIfVisible(ONLINE_HEARTBEAT_INTERVAL_MS - 5_000);
    }, ONLINE_HEARTBEAT_INTERVAL_MS);

    function handleVisibilityChange() {
      if (document.visibilityState === "visible") {
        sendHeartbeatIfVisible(ONLINE_HEARTBEAT_INTERVAL_MS);
      }
    }

    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, []);

  return null;
}
