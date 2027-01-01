import { api } from "./api";
import type { Complaint, ComplaintDetail } from "../types";

export interface CreateComplaintPayload {
  title: string;
  description: string;
  category: string;
  severity: string;
  safety_risk: boolean;
  location: { latitude: number; longitude: number; address?: string };
  image_url?: string;
}

export async function createComplaint(payload: CreateComplaintPayload) {
  const res = await api.post("/api/complaints", payload);
  return res.data.data as Complaint;
}

export type ComplaintView = "all" | "open" | "waiting" | "escalated" | "critical" | "resolved";
export interface ComplaintQuery {
  view?: ComplaintView;
  q?: string;
  sort?: "newest" | "priority" | "risk" | "next";
  skip?: number;
  limit?: number;
}
export interface ComplaintPage { items: Complaint[]; total: number; counts: Record<ComplaintView, number> }

export async function listComplaints(params: ComplaintQuery = {}) {
  const res = await api.get("/api/complaints", { params });
  return res.data.data as ComplaintPage;
}

export async function getComplaint(id: number) {
  const res = await api.get(`/api/complaints/${id}`);
  return res.data.data as ComplaintDetail;
}

export async function changeStatus(id: number, status: string, description?: string) {
  const res = await api.post(`/api/complaints/${id}/status`, { status, description });
  return res.data.data as Complaint;
}

export async function acknowledgeComplaint(id: number, note?: string) {
  const res = await api.post(`/api/complaints/${id}/acknowledge`, { note });
  return res.data.data;
}

export async function resolveComplaint(id: number, description: string, evidence_url?: string) {
  const res = await api.post(`/api/complaints/${id}/resolve`, { description, evidence_url });
  return res.data.data;
}

export async function closeComplaint(id: number) {
  const res = await api.post(`/api/complaints/${id}/close`);
  return res.data;
}

export async function reopenComplaint(id: number, reason: string) {
  const res = await api.post(`/api/complaints/${id}/reopen`, { reason });
  return res.data;
}

export async function getAssignableOfficers(id: number) {
  const res = await api.get(`/api/complaints/${id}/assignable-officers`);
  return res.data.data;
}

export async function assignToOfficer(id: number, officer_id: number) {
  const res = await api.post(`/api/complaints/${id}/assign`, { officer_id });
  return res.data;
}

export async function reassignComplaint(id: number, new_officer_id: number, reason?: string) {
  const res = await api.post(`/api/complaints/${id}/reassign`, { new_officer_id, reason });
  return res.data.data;
}

export async function analyzeImage(image_url: string, description?: string) {
  const res = await api.post("/api/ai/analyze-image", { image_url, description });
  return res.data.data;
}

export async function generateComplaintText(
  citizen_description: string, category: string, severity: string, safety_risk: boolean, address?: string
) {
  const res = await api.post("/api/ai/generate-complaint", { citizen_description, category, severity, safety_risk, address });
  return res.data.data;
}

export async function uploadImage(file: File) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await api.post("/api/uploads/image", formData, { headers: { "Content-Type": "multipart/form-data" } });
  return res.data.data as { url: string };
}

/** Permanently removes the complaint and its history. */
export async function withdrawComplaint(id: number) {
  return (await api.delete(`/api/complaints/${id}`)).data;
}

export async function getRiskExplanation(id: number) {
  const res = await api.get(`/api/complaints/${id}/risk-explanation`);
  return res.data.data as {
    risk: number; method: string; note: string; baseline: number | null;
    contributions: { feature: string; value: string | number | boolean; effect: number }[];
  };
}
