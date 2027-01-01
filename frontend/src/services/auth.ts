import { api } from "./api";
import type { User } from "../types";

export async function login(email: string, password: string) {
  const res = await api.post("/api/auth/login", { email, password });
  return res.data.data as { access_token: string; user: User };
}

export async function register(name: string, email: string, password: string) {
  const res = await api.post("/api/auth/register", { name, email, password });
  return res.data.data as { access_token: string; user: User };
}

export async function fetchMe() {
  const res = await api.get("/api/auth/me");
  return res.data.data as User;
}

export async function authOptions() {
  return (await api.get("/api/auth/options")).data.data as { resetByEmail: boolean; emailUpdates: boolean };
}
export async function forgotPassword(email: string) {
  return (await api.post("/api/auth/forgot-password", { email })).data.message as string;
}
export async function resetPassword(token: string, password: string) {
  return (await api.post("/api/auth/reset-password", { token, password })).data.message as string;
}
export async function changePassword(current_password: string, new_password: string) {
  return (await api.post("/api/auth/change-password", { current_password, new_password })).data.data as { access_token: string; user: User };
}
export async function signOutEverywhere() {
  await api.post("/api/auth/sign-out-everywhere");
}
export async function sendConfirmation() {
  return (await api.post("/api/auth/send-confirmation")).data.message as string;
}
export async function setEmailUpdates(enabled: boolean) {
  return (await api.put("/api/auth/email-updates", { enabled })).data as { data: User; message: string };
}
/** The links in emails. */
export async function confirmEmail(token: string) {
  return (await api.post("/api/auth/confirm-email", { token })).data.message as string;
}
export async function stopEmails(token: string) {
  return (await api.post("/api/auth/stop-emails", { token })).data.message as string;
}
