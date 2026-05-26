"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Copy } from "lucide-react";
import { ApiError } from "@/lib/api";
import { absoluteTimestamp, relativeTimestamp, shortId, statusTone } from "@/lib/format";

export function StatusDot({ status, pulse = false }: { status: string; pulse?: boolean }) {
  return <span className={`status-dot status-${statusTone(status)} ${pulse ? "status-pulse" : ""}`} aria-hidden="true" />;
}

export function RelativeTime({ value }: { value: string }) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const interval = window.setInterval(() => setNow(Date.now()), 30000);
    return () => window.clearInterval(interval);
  }, []);

  return <time title={absoluteTimestamp(value)} dateTime={value}>{relativeTimestamp(value, now)}</time>;
}

export function CopyId({
  value,
  truncate = true,
  className = ""
}: {
  value: string | null;
  truncate?: boolean;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);

  async function copy(event: React.MouseEvent) {
    event.stopPropagation();
    if (!value) return;
    await navigator.clipboard.writeText(value);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  if (!value) return <span className={className}>n/a</span>;
  return (
    <button type="button" className={`copy-id ${className}`} onClick={copy} title={`Copy ${value}`}>
      <span>{truncate ? shortId(value) : value}</span>
      <Copy size={12} />
      {copied && <span className="copy-tooltip">Copied &#10003;</span>}
    </button>
  );
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: React.ReactNode }) {
  return (
    <div className="empty-state">
      <div className="empty-glyph">&#9675;</div>
      <p>{title}</p>
      {hint && <small>{hint}</small>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  const status = error instanceof ApiError ? `HTTP ${error.status}` : "REQUEST ERROR";
  return (
    <div className="error-state" role="alert">
      <AlertTriangle size={16} />
      <div>
        <strong>Failed to load</strong>
        <div>{status}</div>
      </div>
      <button type="button" className="ghost-button" onClick={onRetry}>Retry</button>
    </div>
  );
}

export function PageHeader({ title, description, aside }: { title: string; description: string; aside?: React.ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <div className="section-label">BLACKBOX LEDGER</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {aside}
    </header>
  );
}

export function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return reduced;
}
