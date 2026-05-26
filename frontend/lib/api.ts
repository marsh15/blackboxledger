import type {
  Conversation,
  ConversationDetail,
  InferenceLog,
  LatencyBucket,
  MetricsSummary,
  Provider,
  ProviderModelBreakdown,
  TimeBucket
} from "@/types/api";

const API_V1 = "/api/v1";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_V1}${path}`, {
    ...options,
    headers: {
      "content-type": "application/json",
      ...(options?.headers || {})
    }
  });
  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, body || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}

function withParams(path: string, params: Record<string, string | number | undefined>) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

export const api = {
  conversations: () => request<Conversation[]>("/conversations"),
  conversation: (id: string) => request<ConversationDetail>(`/conversations/${id}`),
  createConversation: (title?: string) =>
    request<Conversation>("/conversations", { method: "POST", body: JSON.stringify({ title }) }),
  cancelConversation: (id: string) => request<Conversation>(`/conversations/${id}/cancel`, { method: "POST" }),
  providers: () => request<Provider[]>("/providers"),
  summary: (hours = 24) => request<MetricsSummary>(withParams("/metrics/summary", { hours })),
  throughput: (hours = 24) => request<TimeBucket[]>(withParams("/metrics/throughput", { hours })),
  errors: (hours = 24) => request<TimeBucket[]>(withParams("/metrics/errors", { hours })),
  latency: (hours = 24) =>
    request<Array<{ created_at: string; latency_ms: number; status: string }>>(
      withParams("/metrics/latency", { hours })
    ),
  latencyBuckets: (hours = 24) =>
    request<LatencyBucket[]>(withParams("/metrics/latency-buckets", { hours })),
  providerBreakdown: (hours = 24) =>
    request<ProviderModelBreakdown[]>(withParams("/metrics/providers", { hours })),
  logs: (params: { limit?: number; status?: string; search?: string } = {}) =>
    request<InferenceLog[]>(withParams("/logs", params)),
  log: (id: string) => request<InferenceLog>(`/logs/${id}`)
};

export function streamChat(
  payload: {
    conversation_id?: string;
    message: string;
    provider?: string;
    model?: string;
  },
  handlers: {
    onConversation: (conversationId: string) => void;
    onToken: (token: string) => void;
    onDone: (data: { conversation_id: string; request_id: string; message: string }) => void;
    onCancelled: (data: { conversation_id: string; request_id: string }) => void;
    onError: (message: string) => void;
  },
  signal?: AbortSignal
) {
  return fetch(`${API_V1}/chat/stream`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
    signal
  }).then(async (response) => {
    if (!response.ok || !response.body) {
      throw new ApiError(response.status, (await response.text()) || `Request failed: ${response.status}`);
    }
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";
      for (const raw of events) {
        const eventLine = raw.split("\n").find((line) => line.startsWith("event: "));
        const dataLine = raw.split("\n").find((line) => line.startsWith("data: "));
        if (!eventLine || !dataLine) continue;
        const event = eventLine.replace("event: ", "");
        const data = JSON.parse(dataLine.replace("data: ", ""));
        if (event === "conversation") handlers.onConversation(data.conversation_id);
        if (event === "token") handlers.onToken(data.content);
        if (event === "done") handlers.onDone(data);
        if (event === "cancelled") handlers.onCancelled(data);
        if (event === "error") handlers.onError(data.message);
      }
    }
  });
}
