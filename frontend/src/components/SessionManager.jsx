import { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import Button from "@cloudscape-design/components/button";
import Modal from "@cloudscape-design/components/modal";
import SpaceBetween from "@cloudscape-design/components/space-between";
import { refreshAccessToken } from "../api/http";
import { logoutRequest } from "../store/auth/authSlice";

function countdownLabel(milliseconds) {
  const seconds = Math.max(0, Math.ceil(milliseconds / 1000));
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

export default function SessionManager() {
  const organization = useSelector((state) => state.auth.organization);
  const dispatch = useDispatch();
  const lastActivityAt = useRef(Date.now());
  const [remaining, setRemaining] = useState(null);
  const activityStorageKey = "eventflow_last_activity_at";

  useEffect(() => {
    if (!organization) {
      setRemaining(null);
      return undefined;
    }

    const idleLimit = Math.max(1, organization.idle_timeout_minutes || 30) * 60_000;
    const warningWindow = Math.max(1, organization.idle_warning_minutes || 2) * 60_000;
    const heartbeatWindow = Math.max(1, organization.session_heartbeat_minutes || 10) * 60_000;
    lastActivityAt.current = Date.now();
    localStorage.setItem(activityStorageKey, String(lastActivityAt.current));
    let lastServerRefreshAt = Date.now();
    let lastActivityBroadcastAt = lastActivityAt.current;
    let hadActivitySinceServerRefresh = false;
    let loggedOut = false;

    const expireSession = () => {
      if (loggedOut) return;
      loggedOut = true;
      dispatch(logoutRequest());
    };

    const recordActivity = () => {
      const now = Date.now();
      if (now - lastActivityAt.current >= idleLimit) {
        expireSession();
        return;
      }
      lastActivityAt.current = now;
      hadActivitySinceServerRefresh = true;
      if (now - lastActivityBroadcastAt >= 1000) {
        localStorage.setItem(activityStorageKey, String(now));
        lastActivityBroadcastAt = now;
      }
      setRemaining(null);
    };

    const timer = window.setInterval(() => {
      const now = Date.now();
      const idleFor = now - lastActivityAt.current;
      const timeLeft = idleLimit - idleFor;
      if (timeLeft <= 0) {
        setRemaining(0);
        expireSession();
        return;
      }
      setRemaining(timeLeft <= warningWindow ? timeLeft : null);

      // Keep the server-side idle marker alive while the browser is active,
      // even when the user is reading a page that makes no API requests.
      if (hadActivitySinceServerRefresh && now - lastServerRefreshAt >= heartbeatWindow) {
        hadActivitySinceServerRefresh = false;
        lastServerRefreshAt = now;
        refreshAccessToken(true).catch(expireSession);
      }
    }, 1000);

    const activityEvents = ["pointerdown", "keydown", "scroll", "touchstart", "mousemove"];
    activityEvents.forEach((eventName) => window.addEventListener(eventName, recordActivity, { passive: true }));
    const syncOtherTab = (event) => {
      if (event.key === activityStorageKey && event.newValue) {
        const otherTabActivity = Number(event.newValue);
        if (Number.isFinite(otherTabActivity) && otherTabActivity > lastActivityAt.current) {
          if (Date.now() - otherTabActivity >= idleLimit) expireSession();
          else {
            lastActivityAt.current = otherTabActivity;
            hadActivitySinceServerRefresh = true;
            setRemaining(null);
          }
        }
      }
      if (event.key === "access_token" && event.newValue === null) expireSession();
    };
    window.addEventListener("storage", syncOtherTab);
    const checkOnResume = () => {
      if (document.visibilityState !== "visible") return;
      recordActivity();
      if (!loggedOut && Date.now() - lastServerRefreshAt >= heartbeatWindow) {
        hadActivitySinceServerRefresh = false;
        lastServerRefreshAt = Date.now();
        refreshAccessToken(true).catch(expireSession);
      }
    };
    document.addEventListener("visibilitychange", checkOnResume);

    return () => {
      window.clearInterval(timer);
      activityEvents.forEach((eventName) => window.removeEventListener(eventName, recordActivity));
      window.removeEventListener("storage", syncOtherTab);
      document.removeEventListener("visibilitychange", checkOnResume);
    };
  }, [organization?.id, dispatch]);

  const warningVisible = Boolean(organization && remaining !== null && remaining > 0);

  async function staySignedIn() {
    try {
      await refreshAccessToken(true);
      lastActivityAt.current = Date.now();
      setRemaining(null);
    } catch {
      dispatch(logoutRequest());
    }
  }

  if (!organization) return null;

  return <Modal
    visible={warningVisible}
    header="Your session is about to expire"
    onDismiss={() => {}}
    closeAriaLabel="Keep session warning open"
    footer={<SpaceBetween direction="horizontal" size="xs"><Button onClick={() => dispatch(logoutRequest())}>Sign out</Button><Button variant="primary" onClick={staySignedIn}>Stay signed in</Button></SpaceBetween>}
  >
    <SpaceBetween size="s">
      <p>You will be signed out after {organization.idle_timeout_minutes} minutes without browser activity.</p>
      <p className="session-countdown" aria-live="polite">{countdownLabel(remaining || 0)}</p>
    </SpaceBetween>
  </Modal>;
}
