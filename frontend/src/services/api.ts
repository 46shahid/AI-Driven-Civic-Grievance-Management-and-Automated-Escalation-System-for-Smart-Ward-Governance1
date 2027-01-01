import axios from "axios";
import { rememberPage } from "../utils/returnTo";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

export const api = axios.create({
  baseURL: API_BASE_URL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("civicai_token");
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

const claims = (token: string): { exp: number; auth: number } | null => {
  try { return JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))); } catch { return null; }
};

let renewing = false;
let leaving = false;
/** Swap the token for a fresh one once it is half used. Called while the person is active, so only idle sessions end. */
export async function keepSessionAlive() {
  const token = localStorage.getItem("civicai_token");
  const c = token && claims(token);
  if (!c || renewing) return;
  const left = c.exp - Date.now() / 1000;
  const renewable = left > 0 && left < 1800;
  if (!renewable) return;
  renewing = true;
  try {
    const fresh = (await api.post("/api/auth/refresh")).data.data.access_token as string;
    // Signed out, or changed password, while this was on its way: keep what is there now.
    if (localStorage.getItem("civicai_token") === token) localStorage.setItem("civicai_token", fresh);
  } catch { /* a 401 is handled below; otherwise the next activity tries again */ } finally { renewing = false; }
}

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const hadSession = localStorage.getItem("civicai_token") !== null;
      const user = JSON.parse(localStorage.getItem("civicai_user") || "null") as { id: number } | null;
      localStorage.removeItem("civicai_token");
      localStorage.removeItem("civicai_user");
      // Several requests can fail together: only the first one redirects.
      if (!leaving && !window.location.pathname.startsWith("/login")) {
        leaving = true;
        if (user) rememberPage(window.location.pathname + window.location.search, user.id);
        window.location.href = hadSession ? "/login?ended=1" : "/login";
      }
    }
    return Promise.reject(error);
  }
);

export function apiErrorMessage(err: any): string {
  return err?.response?.data?.message || err?.response?.data?.error || err?.message || "Something went wrong";
}
