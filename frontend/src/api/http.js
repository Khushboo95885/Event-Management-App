import axios from "axios";
import { authAnonymous } from "../store/auth/authSlice";
import { showFlash } from "../store/flash/flashSlice";
import { clearToken, getToken } from "../utils/token";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "",
  headers: {
    "Content-Type": "application/json",
  },
});

let store = null;

export function attachStore(nextStore) {
  store = nextStore;
}

function errorMessage(error) {
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (!error.response) return "Cannot reach the server. Check that the API is running.";
  return "Something went wrong. Please try again.";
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
  (error) => {
    const status = error.response?.status;
    const url = error.config?.url || "";
    const isSessionCheck = url.includes("/api/auth/me");

    if (status === 401 && !isSessionCheck && !url.includes("/api/auth/login")) {
      clearToken();
      store?.dispatch(authAnonymous());
    }

    if (store && !error.config?.skipErrorFlash && !isSessionCheck) {
      store.dispatch(showFlash({ type: "error", content: errorMessage(error) }));
    }

    return Promise.reject(error);
  },
);

export const get = (url, config = {}) => api.get(url, config);

export const post = (url, data, config = {}) => api.post(url, data, config);

export const put = (url, data, config = {}) => api.put(url, data, config);

export const del = (url, config = {}) => api.delete(url, config);

export default api;
