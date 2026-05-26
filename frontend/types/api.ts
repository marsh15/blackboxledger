export type Conversation = {
  id: string;
  title: string | null;
  status: string;
  created_at: string;
  updated_at: string;
};

export type Message = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  token_count: number | null;
  request_id: string | null;
  status: string | null;
  total_tokens: number | null;
  latency_ms: number | null;
  provider: string | null;
  model: string | null;
  created_at: string;
};

export type ConversationDetail = Conversation & {
  messages: Message[];
};

export type MetricsSummary = {
  total_requests: number;
  success_count: number;
  error_count: number;
  cancelled_count: number;
  error_rate: number;
  success_rate: number;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
  total_tokens: number;
  previous_total_requests: number;
  previous_success_rate: number | null;
  previous_error_rate: number | null;
  previous_avg_latency_ms: number | null;
  previous_p95_latency_ms: number | null;
};

export type TimeBucket = {
  bucket: string;
  count: number;
};

export type LatencyBucket = {
  bucket: string;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
};

export type ProviderModelBreakdown = {
  provider: string;
  model: string;
  requests: number;
  avg_latency_ms: number | null;
  error_rate: number;
  avg_tokens: number | null;
};

export type InferenceLog = {
  id: string;
  request_id: string;
  conversation_id: string | null;
  provider: string;
  model: string;
  status: string;
  latency_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  input_preview: string | null;
  output_preview: string | null;
  error_type: string | null;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
  created_at: string;
  log_metadata: Record<string, unknown> | null;
};

export type Provider = {
  id: string;
  label: string;
  model: string;
  enabled: boolean;
  is_default: boolean;
};
