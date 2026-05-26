"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { api } from "@/lib/api";
import { absoluteTimestamp, formatNumber } from "@/lib/format";
import { CopyId, ErrorState, PageHeader, StatusDot } from "@/components/ui";

export default function LogDetailPage({ params }: { params: { id: string } }) {
  const query = useQuery({
    queryKey: ["logs", params.id],
    queryFn: () => api.log(params.id)
  });

  if (query.error) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (!query.data) return <div className="loading-panel panel">LOADING TRACE...</div>;
  const log = query.data;
  const redactedFields = Array.isArray(log.log_metadata?.redacted_fields)
    ? log.log_metadata.redacted_fields.filter((field): field is string => typeof field === "string")
    : [];
  const routedModel = typeof log.log_metadata?.routed_model === "string"
    ? log.log_metadata.routed_model
    : null;

  const rows: Array<{ label: string; value: React.ReactNode }> = [
    { label: "REQUEST ID", value: <CopyId value={log.request_id} truncate={false} /> },
    { label: "PROVIDER", value: log.provider },
    { label: "MODEL", value: log.model },
    ...(routedModel ? [{ label: "ROUTED MODEL", value: routedModel }] : []),
    { label: "STATUS", value: <span className="detail-status"><StatusDot status={log.status} />{log.status}</span> },
    { label: "LATENCY", value: log.latency_ms === null ? "n/a" : `${formatNumber(log.latency_ms)}ms` },
    { label: "TOKENS IN", value: formatNumber(log.input_tokens) },
    { label: "TOKENS OUT", value: formatNumber(log.output_tokens) },
    { label: "TOTAL TOKENS", value: formatNumber(log.total_tokens) },
    { label: "CONVERSATION", value: <CopyId value={log.conversation_id} truncate={false} /> },
    { label: "STARTED AT", value: absoluteTimestamp(log.started_at) },
    { label: "COMPLETED AT", value: log.completed_at ? absoluteTimestamp(log.completed_at) : "n/a" }
  ];

  return (
    <div>
      <PageHeader
        title="TRACE DETAIL"
        description="Request metadata and persisted redacted telemetry previews."
        aside={<Link href="/logs" className="ghost-button detail-back"><ArrowLeft size={13} /> Back to logs</Link>}
      />

      <div className="detail-layout">
        <section className="detail-metadata">
          {rows.map((row) => (
            <div key={row.label} className="metadata-row panel">
              <label>{row.label}</label>
              <div className="display-type">{row.value}</div>
            </div>
          ))}
        </section>

        <section className="preview-stack">
          <PreviewPanel
            title="INPUT PREVIEW"
            content={log.input_preview}
            redacted={redactedFields.includes("input_preview")}
          />
          <PreviewPanel
            title="OUTPUT PREVIEW"
            content={log.output_preview}
            redacted={redactedFields.includes("output_preview")}
          />
          {log.error_message && (
            <section className="preview-panel error-panel">
              <h2>ERROR DETAIL</h2>
              {redactedFields.includes("error_message") && <span className="redacted-badge">PII REDACTED</span>}
              <pre>{log.error_type ? `${log.error_type}: ` : ""}{log.error_message}</pre>
            </section>
          )}
        </section>
      </div>
    </div>
  );
}

function PreviewPanel({ title, content, redacted }: { title: string; content: string | null; redacted: boolean }) {
  return (
    <section className="preview-panel panel">
      <h2>{title}</h2>
      {redacted && <span className="redacted-badge">PII REDACTED</span>}
      <pre>{content || "n/a"}</pre>
    </section>
  );
}
