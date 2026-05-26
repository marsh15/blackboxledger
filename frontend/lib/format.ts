export function formatNumber(value: number | null | undefined, maximumFractionDigits = 0) {
  if (value === null || value === undefined) return "n/a";
  return Intl.NumberFormat(undefined, { maximumFractionDigits }).format(value);
}

export function shortId(value: string | null | undefined) {
  return value ? value.slice(0, 8) : "n/a";
}

function timestampDate(value: string) {
  const hasTimezone = /(?:Z|[+-]\d{2}:\d{2})$/.test(value);
  return new Date(hasTimezone ? value : `${value}Z`);
}

export function absoluteTimestamp(value: string) {
  return timestampDate(value).toISOString().replace("T", " ").replace(".000Z", " UTC").replace("Z", " UTC");
}

export function relativeTimestamp(value: string, now = Date.now()) {
  const seconds = Math.round((timestampDate(value).getTime() - now) / 1000);
  const absolute = Math.abs(seconds);
  const formatter = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
  if (absolute < 60) return "just now";
  if (absolute < 3600) return formatter.format(Math.round(seconds / 60), "minute");
  if (absolute < 86400) return formatter.format(Math.round(seconds / 3600), "hour");
  return formatter.format(Math.round(seconds / 86400), "day");
}

export function statusTone(status: string) {
  if (status === "success") return "success";
  if (status === "timeout") return "warning";
  if (status === "error" || status === "cancelled") return "danger";
  return "neutral";
}
