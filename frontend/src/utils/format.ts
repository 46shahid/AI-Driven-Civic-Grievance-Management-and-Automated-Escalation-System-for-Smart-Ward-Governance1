/** The API sends UTC times without a zone. Without this, browsers read them as local time. */
export function parseDate(value: string): Date {
  return new Date(/(Z|[+-]\d\d:?\d\d)$/.test(value) ? value : `${value}Z`);
}

export function formatDateTime(value: string | null | undefined): string {
  return value ? parseDate(value).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "–";
}

export function formatDate(value: string | null | undefined): string {
  return value ? parseDate(value).toLocaleDateString(undefined, { dateStyle: "medium" }) : "–";
}

export function timeUntil(value: string | null | undefined): string {
  if (!value) return "–";
  const diff = parseDate(value).getTime() - Date.now();
  const minutes = Math.floor(Math.abs(diff) / 60000);
  const h = Math.floor(minutes / 60);
  const label = h >= 48 ? `${Math.floor(h / 24)} days` : h > 0 ? `${h} h ${minutes % 60} min` : `${minutes} min`;
  return diff < 0 ? `overdue by ${label}` : `${label} left`;
}

export const isOverdue = (value: string | null | undefined) => !!value && parseDate(value).getTime() < Date.now();

/** IN_PROGRESS -> In progress */
export function humanize(value: string): string {
  const s = value.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const PRIORITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
/** Most urgent first, whatever order the API used. */
export const byPriorityOrder = (o: Record<string, number>) => Object.fromEntries(PRIORITIES.filter((p) => p in o).map((p) => [p, o[p]]));

export const CATEGORIES = [
  "Pothole", "Road Damage", "Garbage", "Broken Streetlight",
  "Water Leakage", "Drainage", "Fallen Tree", "Damaged Road Sign", "General Civic Issue",
];
