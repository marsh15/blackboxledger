"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import type { MetricsSummary } from "@/types/api";
import { EmptyState, ErrorState, PageHeader, useReducedMotion } from "@/components/ui";

type MetricCard = {
  label: string;
  value: number | null;
  suffix: string;
  decimals: number;
  delta: string | null;
  glow?: string;
  accent?: string;
};

function change(current: number | null, previous: number | null, percentagePoints = false) {
  if (current === null || previous === null || (!percentagePoints && previous === 0)) return null;
  const delta = percentagePoints ? (current - previous) * 100 : ((current - previous) / previous) * 100;
  const arrow = delta > 0 ? "\u2191" : delta < 0 ? "\u2193" : "\u2192";
  return `${arrow} ${Math.abs(delta).toFixed(1)}${percentagePoints ? " pp" : "%"} vs prior 24h`;
}

function CountUp({ value, suffix = "", decimals = 0 }: { value: number | null; suffix?: string; decimals?: number }) {
  const reduced = useReducedMotion();
  const [visible, setVisible] = useState(reduced ? value : 0);

  useEffect(() => {
    if (value === null || reduced) {
      setVisible(value);
      return;
    }
    let frame = 0;
    const start = performance.now();
    function animate(now: number) {
      const progress = Math.min((now - start) / 800, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setVisible(value! * eased);
      if (progress < 1) frame = window.requestAnimationFrame(animate);
    }
    frame = window.requestAnimationFrame(animate);
    return () => window.cancelAnimationFrame(frame);
  }, [reduced, value]);

  return <>{visible === null ? "n/a" : formatNumber(visible, decimals)}{visible === null ? "" : suffix}</>;
}

function cards(summary: MetricsSummary): MetricCard[] {
  return [
    {
      label: "TOTAL REQUESTS",
      value: summary.total_requests,
      suffix: "",
      decimals: 0,
      delta: change(summary.total_requests, summary.previous_total_requests)
    },
    {
      label: "SUCCESS RATE",
      value: summary.success_rate * 100,
      suffix: "%",
      decimals: 1,
      delta: change(summary.success_rate, summary.previous_success_rate, true),
      glow: summary.success_rate > 0.98 ? "metric-good" : ""
    },
    {
      label: "AVG LATENCY",
      value: summary.avg_latency_ms,
      suffix: "ms",
      decimals: 0,
      delta: change(summary.avg_latency_ms, summary.previous_avg_latency_ms)
    },
    {
      label: "P95 LATENCY",
      value: summary.p95_latency_ms,
      suffix: "ms",
      decimals: 0,
      delta: change(summary.p95_latency_ms, summary.previous_p95_latency_ms),
      accent: "amber"
    },
    {
      label: "ERROR RATE",
      value: summary.error_rate * 100,
      suffix: "%",
      decimals: 1,
      delta: change(summary.error_rate, summary.previous_error_rate, true),
      glow: summary.error_rate > 0.05 ? "metric-bad" : ""
    }
  ];
}

const tooltipStyle = {
  background: "#17171F",
  border: "1px solid #2E2E42",
  borderRadius: "3px",
  color: "#E8E8F0",
  fontFamily: "var(--font-chrome)"
};

export default function DashboardPage() {
  const summary = useQuery({ queryKey: ["metrics", "summary", 24], queryFn: () => api.summary(24) });
  const throughput = useQuery({ queryKey: ["metrics", "throughput", 24], queryFn: () => api.throughput(24) });
  const latency = useQuery({ queryKey: ["metrics", "latency-buckets", 24], queryFn: () => api.latencyBuckets(24) });
  const providers = useQuery({ queryKey: ["metrics", "providers", 24], queryFn: () => api.providerBreakdown(24) });
  const metricCards = summary.data ? cards(summary.data) : [];
  const maxTokens = useMemo(
    () => Math.max(...(providers.data || []).map((row) => row.avg_tokens || 0), 1),
    [providers.data]
  );

  return (
    <div>
      <PageHeader title="SYSTEM OVERVIEW" description="Inference health and throughput across the rolling last 24 hours." />
      {summary.error ? <ErrorState error={summary.error} onRetry={() => void summary.refetch()} /> : (
        <div className="metrics-grid">
          {metricCards.map((card) => (
            <article key={card.label} className={`metric-card panel ${card.glow || ""}`}>
              <div className="metric-label">{card.label}</div>
              <div className={`metric-value ${card.accent || ""}`}>
                <CountUp value={card.value} suffix={card.suffix} decimals={card.decimals} />
              </div>
              <div className="metric-delta">{card.delta || "No prior-period baseline"}</div>
            </article>
          ))}
        </div>
      )}

      <div className="charts-grid">
        <section className="chart-card panel chart-throughput">
          <h2>THROUGHPUT OVER TIME</h2>
          {throughput.error ? <ErrorState error={throughput.error} onRetry={() => void throughput.refetch()} /> : throughput.data?.length ? (
            <div className="chart-box">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={throughput.data}>
                  <defs>
                    <linearGradient id="throughputFill" x1="0" x2="0" y1="0" y2="1">
                      <stop offset="0%" stopColor="#00F5A0" stopOpacity={0.4} />
                      <stop offset="100%" stopColor="#00F5A0" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="bucket" tickFormatter={(value) => value.slice(11)} tick={{ fill: "#6B6B85", fontSize: 10 }} axisLine={{ stroke: "#1E1E2A" }} tickLine={false} />
                  <YAxis tick={{ fill: "#6B6B85", fontSize: 10 }} axisLine={false} tickLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Area type="monotone" dataKey="count" stroke="#00F5A0" strokeWidth={2} fill="url(#throughputFill)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : <EmptyState title="No throughput in this window." />}
        </section>

        <section className="chart-card panel">
          <h2>LATENCY DISTRIBUTION</h2>
          {latency.error ? <ErrorState error={latency.error} onRetry={() => void latency.refetch()} /> : latency.data?.length ? (
            <div className="chart-box">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={latency.data}>
                  <XAxis dataKey="bucket" tickFormatter={(value) => value.slice(11)} tick={{ fill: "#6B6B85", fontSize: 10 }} axisLine={{ stroke: "#1E1E2A" }} tickLine={false} />
                  <YAxis tick={{ fill: "#6B6B85", fontSize: 10 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Bar dataKey="avg_latency_ms" name="Avg" fill="#4D9EFF" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="p95_latency_ms" name="P95" fill="#F5A623" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : <EmptyState title="No latency samples in this window." />}
        </section>
      </div>

      <section className="breakdown panel">
        <h2>PROVIDER / MODEL BREAKDOWN</h2>
        {providers.error ? <ErrorState error={providers.error} onRetry={() => void providers.refetch()} /> : providers.data?.length ? (
          <table>
            <thead>
              <tr>
                <th>Provider</th>
                <th>Model</th>
                <th>Requests</th>
                <th>Avg Latency</th>
                <th>Error Rate</th>
                <th>Token Avg</th>
              </tr>
            </thead>
            <tbody>
              {providers.data.map((row) => (
                <tr key={`${row.provider}:${row.model}`}>
                  <td><span className={`provider-swatch provider-${row.provider.toLowerCase()}`} />{row.provider}</td>
                  <td>{row.model}</td>
                  <td>{formatNumber(row.requests)}</td>
                  <td>{row.avg_latency_ms === null ? "n/a" : `${formatNumber(row.avg_latency_ms)}ms`}</td>
                  <td className={row.error_rate > 0.05 ? "bad-value" : ""}>{(row.error_rate * 100).toFixed(1)}%</td>
                  <td className="token-cell">
                    <span className="token-bar"><i style={{ width: `${((row.avg_tokens || 0) / maxTokens) * 100}%` }} /></span>
                    {row.avg_tokens === null ? "n/a" : formatNumber(row.avg_tokens)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <EmptyState title="No provider activity in this window." />}
      </section>
    </div>
  );
}
