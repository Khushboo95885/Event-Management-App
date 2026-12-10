import axios from "axios";
import { authAnonymous } from "../store/auth/authSlice";
import { showFlash } from "../store/flash/flashSlice";
import { clearToken, getToken, saveToken } from "../utils/token";

const apiBaseUrl =
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD ? "https://event-management-api-nmju.onrender.com" : "");

const api = axios.create({
  baseURL: apiBaseUrl,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

export function getAssetUrl(path) {
  return new URL(path, apiBaseUrl || window.location.origin).toString();
}

let store = null;
let refreshPromise = null;
const getRequestsInFlight = new Map();

export function attachStore(nextStore) {
  store = nextStore;
}

function backendErrorMessage(error) {
  const data = error.response?.data;
  if (typeof data === "string" && data.trim()) return data.trim();
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) return data.detail.map((item) => item.msg).filter(Boolean).join(" · ");
  if (typeof data?.message === "string") return data.message;
  return error.response?.statusText || (!error.response ? error.message : null);
}

export function refreshAccessToken(showError = false) {
  if (!refreshPromise) {
    const requestRefresh = () => api.post("/api/auth/refresh", null, { skipAuthRefresh: true, skipErrorFlash: true })
      .then((response) => {
        saveToken(response.data.access_token);
        return response.data;
      });
    const lockedRefresh = () => (navigator.locks?.request
      ? navigator.locks.request("eventflow-refresh-token", requestRefresh)
      : requestRefresh());
    refreshPromise = lockedRefresh().finally(() => { refreshPromise = null; });
  }
  if (!showError) return refreshPromise;
  return refreshPromise.catch((error) => {
    const message = backendErrorMessage(error);
    if (store && message) store.dispatch(showFlash({ type: "error", content: message }));
    return Promise.reject(error);
  });
}

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (config.data instanceof FormData && typeof config.headers.delete === "function") {
    config.headers.delete("Content-Type");
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status;
    const url = error.config?.url || "";
    const isSessionCheck = url.includes("/api/auth/me");
    const isAuthFlow = /\/api\/auth\/(login|register|refresh|logout)/.test(url);
    const request = error.config || {};

    if (status === 401 && !isAuthFlow && !request.skipAuthRefresh && !request._refreshAttempted) {
      request._refreshAttempted = true;
      try {
        await refreshAccessToken(false);
        request.headers = request.headers || {};
        request.headers.Authorization = `Bearer ${getToken()}`;
        return api.request(request);
      } catch (refreshError) {
        clearToken();
        store?.dispatch(authAnonymous());
        const message = backendErrorMessage(refreshError);
        if (store && !request.skipErrorFlash && !isSessionCheck && message) {
          store.dispatch(showFlash({ type: "error", content: message }));
        }
        return Promise.reject(refreshError);
    }
    }

    if (status === 401 && (isAuthFlow || request._refreshAttempted)) {
      clearToken();
      if (!url.includes("/api/auth/refresh")) store?.dispatch(authAnonymous());
    }

    const message = backendErrorMessage(error);
    if (store && !request.skipErrorFlash && !isSessionCheck && message) {
      store.dispatch(showFlash({ type: "error", content: message }));
    }

    return Promise.reject(error);
  },
);

export const get = (url, config = {}) => {
  const key = `${url}:${JSON.stringify(config.params || {})}:${getToken() || "anonymous"}`;
  if (getRequestsInFlight.has(key)) return getRequestsInFlight.get(key);
  const request = api.get(url, config).finally(() => getRequestsInFlight.delete(key));
  getRequestsInFlight.set(key, request);
  return request;
};

export const post = (url, data, config = {}) => api.post(url, data, config);

export const put = (url, data, config = {}) => api.put(url, data, config);

export const del = (url, config = {}) => api.delete(url, config);

export default api;
