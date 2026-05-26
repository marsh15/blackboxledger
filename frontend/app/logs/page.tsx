"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { CopyId, EmptyState, ErrorState, PageHeader, RelativeTime, StatusDot } from "@/components/ui";

const statuses = ["all", "success", "error", "cancelled", "timeout"];

export default function LogsPage() {
  const router = useRouter();
  const previousIds = useRef<Set<string> | null>(null);
  const flashTimer = useRef<number | null>(null);
  const [status, setStatus] = useState("all");
  const [searchDraft, setSearchDraft] = useState("");
  const [search, setSearch] = useState("");
  const [live, setLive] = useState(true);
  const [freshIds, setFreshIds] = useState<Set<string>>(new Set());

  useEffect(() => {
    const timer = window.setTimeout(() => setSearch(searchDraft.trim()), 250);
    return () => window.clearTimeout(timer);
  }, [searchDraft]);

  const query = useQuery({
    queryKey: ["logs", { status, search }],
    queryFn: () => api.logs({ limit: 100, status: status === "all" ? undefined : status, search }),
    refetchInterval: live ? 3000 : false
  });

  useEffect(() => {
    if (!query.data) return;
    const ids = new Set(query.data.map((log) => log.id));
    if (previousIds.current && live) {
      const incoming = new Set(query.data.filter((log) => !previousIds.current!.has(log.id)).map((log) => log.id));
      if (incoming.size) {
        setFreshIds(incoming);
        if (flashTimer.current) window.clearTimeout(flashTimer.current);
        flashTimer.current = window.setTimeout(() => setFreshIds(new Set()), 1200);
      }
    }
    previousIds.current = ids;
    return () => {
      if (flashTimer.current) window.clearTimeout(flashTimer.current);
    };
  }, [live, query.data]);

  const maximumLatency = useMemo(
    () => Math.max(...(query.data || []).map((log) => log.latency_ms || 0), 1),
    [query.data]
  );

  return (
    <div>
      <PageHeader
        title="INFERENCE LOGS"
        description="A live tail of model calls, status changes, tokens, and latency."
        aside={(
          <button type="button" className={`live-toggle ${live ? "enabled" : ""}`} onClick={() => setLive((value) => !value)}>
            <StatusDot status={live ? "success" : "idle"} pulse={live} />
            LIVE
          </button>
        )}
      />

      <div className="log-controls panel">
        <label className="log-search">
          <Search size={15} />
          <input
            value={searchDraft}
            onChange={(event) => setSearchDraft(event.target.value)}
            placeholder="Filter request ID, model, or conversation ID"
            aria-label="Search inference logs"
          />
        </label>
        <div className="status-filters" aria-label="Filter by status">
          {statuses.map((value) => (
            <button
              type="button"
              key={value}
              className={value === status ? "active" : ""}
              onClick={() => setStatus(value)}
            >
              {value}
            </button>
          ))}
        </div>
      </div>

      <section className="log-table panel">
        {query.error ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : query.data?.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Timestamp</th>
                  <th>Request ID</th>
                  <th>Provider</th>
                  <th>Model</th>
                  <th>Latency</th>
                  <th>Tokens</th>
                  <th>Conversation</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {query.data.map((log) => {
                  const latencyRatio = ((log.latency_ms || 0) / maximumLatency) * 100;
                  const latencyTone = latencyRatio > 70 ? "high" : latencyRatio > 40 ? "medium" : "low";
                  return (
                    <tr
                      key={log.id}
                      className={freshIds.has(log.id) ? "fresh-row" : ""}
                      onClick={() => router.push(`/logs/${log.id}`)}
                    >
                      <td className="status-cell"><StatusDot status={log.status} />{log.status}</td>
                      <td><RelativeTime value={log.created_at} /></td>
                      <td><CopyId value={log.request_id} /></td>
                      <td>{log.provider}</td>
                      <td>{log.model}</td>
                      <td className="latency-cell">
                        <span className={`latency-bar ${latencyTone}`}><i style={{ width: `${latencyRatio}%` }} /></span>
                        {log.latency_ms === null ? "n/a" : `${formatNumber(log.latency_ms)}ms`}
                      </td>
                      <td>{log.total_tokens === null ? "n/a" : formatNumber(log.total_tokens)}</td>
                      <td><CopyId value={log.conversation_id} /></td>
                      <td className="row-arrow"><ArrowRight size={14} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title={status === "all" && !search ? "No inference logs ingested yet." : "No logs match this filter."}
            hint={status === "all" && !search ? "Send a message in the chat to generate logs." : undefined}
          />
        )}
      </section>
    </div>
  );
}
