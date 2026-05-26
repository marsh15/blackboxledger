"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUp, Square } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, streamChat } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import type { Message } from "@/types/api";
import { EmptyState, RelativeTime, StatusDot } from "@/components/ui";

export default function ChatPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const abortRef = useRef<AbortController | null>(null);
  const pendingAssistantRef = useRef<string | null>(null);
  const streamingConversationRef = useRef<string | undefined>();
  const telemetryTimerRef = useRef<number | null>(null);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [draft, setDraft] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loadedStatus, setLoadedStatus] = useState<string | undefined>();
  const [provider, setProvider] = useState("");

  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: api.conversations,
    refetchInterval: 3000
  });
  const providers = useQuery({
    queryKey: ["providers"],
    queryFn: api.providers
  });

  const activeConversation = useMemo(
    () => conversations.data?.find((conversation) => conversation.id === conversationId),
    [conversations.data, conversationId]
  );
  const cancelled = (activeConversation?.status || loadedStatus) === "cancelled";
  const selectedProvider = providers.data?.find((item) => item.id === provider);

  useEffect(() => {
    if (!providers.data?.length || provider) return;
    const initial = providers.data.find((item) => item.is_default && item.enabled)
      || providers.data.find((item) => item.enabled);
    if (initial) setProvider(initial.id);
  }, [provider, providers.data]);

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("conversation");
    if (id) void loadConversation(id, false);
    return () => {
      if (telemetryTimerRef.current) window.clearTimeout(telemetryTimerRef.current);
      abortRef.current?.abort();
    };
    // The URL selects the initial thread only; in-page actions control selection afterwards.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function loadConversation(id: string, updateUrl = true) {
    try {
      const detail = await api.conversation(id);
      setConversationId(id);
      setMessages(detail.messages);
      setLoadedStatus(detail.status);
      const mostRecentProvider = [...detail.messages].reverse().find((message) => message.provider)?.provider;
      if (mostRecentProvider && providers.data?.some((item) => item.id === mostRecentProvider && item.enabled)) {
        setProvider(mostRecentProvider);
      }
      setError(null);
      if (updateUrl) router.replace(`/chat?conversation=${id}`);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Unable to load conversation");
    }
  }

  function startNew() {
    if (telemetryTimerRef.current) window.clearTimeout(telemetryTimerRef.current);
    setConversationId(undefined);
    setMessages([]);
    setDraft("");
    setError(null);
    setLoadedStatus(undefined);
    router.replace("/chat");
  }

  async function refreshUntilTelemetry(id: string, requestId: string, attempt = 0) {
    try {
      const detail = await api.conversation(id);
      if (conversationId === id || streamingConversationRef.current === id) setMessages(detail.messages);
      const matching = detail.messages.find((message) => message.request_id === requestId);
      if ((!matching || matching.latency_ms === null) && attempt < 10) {
        telemetryTimerRef.current = window.setTimeout(
          () => void refreshUntilTelemetry(id, requestId, attempt + 1),
          1000
        );
      }
    } catch {
      if (attempt < 4) {
        telemetryTimerRef.current = window.setTimeout(
          () => void refreshUntilTelemetry(id, requestId, attempt + 1),
          1000
        );
      }
    }
  }

  async function sendMessage() {
    const content = draft.trim();
    if (!content || !provider || streaming || cancelled) return;
    setDraft("");
    setStreaming(true);
    setError(null);
    const optimisticUser: Message = {
      id: crypto.randomUUID(),
      conversation_id: conversationId || "pending",
      role: "user",
      content,
      token_count: null,
      request_id: null,
      status: null,
      total_tokens: null,
      latency_ms: null,
      provider: null,
      model: null,
      created_at: new Date().toISOString()
    };
    const optimisticAssistant: Message = {
      id: crypto.randomUUID(),
      conversation_id: conversationId || "pending",
      role: "assistant",
      content: "",
      token_count: null,
      request_id: null,
      status: null,
      total_tokens: null,
      latency_ms: null,
      provider,
      model: selectedProvider?.model || null,
      created_at: new Date().toISOString()
    };
    pendingAssistantRef.current = optimisticAssistant.id;
    setMessages((current) => [...current, optimisticUser, optimisticAssistant]);
    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat(
        { conversation_id: conversationId, message: content, provider },
        {
          onConversation: (id) => {
            streamingConversationRef.current = id;
            setConversationId(id);
            setLoadedStatus("active");
            router.replace(`/chat?conversation=${id}`);
          },
          onToken: (token) => {
            setMessages((current) =>
              current.map((message) =>
                message.id === optimisticAssistant.id
                  ? { ...message, content: message.content + token }
                  : message
              )
            );
          },
          onDone: (data) => {
            setConversationId(data.conversation_id);
            setMessages((current) =>
              current.map((message) =>
                message.id === optimisticAssistant.id ? { ...message, request_id: data.request_id } : message
              )
            );
            void queryClient.invalidateQueries({ queryKey: ["conversations"] });
            void queryClient.invalidateQueries({ queryKey: ["metrics"] });
            void queryClient.invalidateQueries({ queryKey: ["logs"] });
            void refreshUntilTelemetry(data.conversation_id, data.request_id);
          },
          onCancelled: (data) => {
            setConversationId(data.conversation_id);
            setLoadedStatus("cancelled");
            setMessages((current) => current.filter((message) => message.id !== optimisticAssistant.id));
            void queryClient.invalidateQueries({ queryKey: ["conversations"] });
            void queryClient.invalidateQueries({ queryKey: ["metrics"] });
            void queryClient.invalidateQueries({ queryKey: ["logs"] });
          },
          onError: (message) => setError(message)
        },
        controller.signal
      );
    } catch (exc) {
      if (!controller.signal.aborted) setError(exc instanceof Error ? exc.message : "Streaming failed");
    } finally {
      setStreaming(false);
      pendingAssistantRef.current = null;
      abortRef.current = null;
    }
  }

  async function cancelActiveConversation() {
    abortRef.current?.abort();
    setMessages((current) =>
      current.filter((message) => message.id !== pendingAssistantRef.current)
    );
    const id = streamingConversationRef.current || conversationId;
    if (id) {
      try {
        await api.cancelConversation(id);
        setLoadedStatus("cancelled");
        await queryClient.invalidateQueries({ queryKey: ["conversations"] });
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : "Cancellation failed");
      }
    }
    setStreaming(false);
  }

  return (
    <div className="chat-layout">
      <aside className="conversation-rail panel">
        <div className="rail-header">
          <span>CONVERSATIONS</span>
          <button type="button" className="outline-button" onClick={startNew}>+ New</button>
        </div>
        {conversations.data?.length ? (
          <div className="conversation-list">
            {conversations.data.map((conversation) => {
              const isStreaming = streaming && conversation.id === conversationId;
              return (
                <div key={conversation.id} className={`conversation-row ${conversation.id === conversationId ? "selected" : ""}`}>
                  <button type="button" className="conversation-select" onClick={() => void loadConversation(conversation.id)}>
                    <StatusDot status={isStreaming ? "success" : conversation.status === "cancelled" ? "cancelled" : "idle"} pulse={isStreaming} />
                    <span>
                      <strong>{conversation.title || "Untitled conversation"}</strong>
                      <RelativeTime value={conversation.updated_at} />
                    </span>
                  </button>
                  <div className="conversation-actions">
                    <button type="button" onClick={() => void loadConversation(conversation.id)}>Resume</button>
                    {conversation.status === "active" && (
                      <button type="button" onClick={async () => {
                        if (streaming && conversation.id === conversationId) {
                          await cancelActiveConversation();
                        } else {
                          await api.cancelConversation(conversation.id);
                          if (conversation.id === conversationId) setLoadedStatus("cancelled");
                          await queryClient.invalidateQueries({ queryKey: ["conversations"] });
                        }
                      }}>Cancel</button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No conversations yet. Start one."
            action={<button type="button" className="primary-button" onClick={startNew}>+ New Conversation</button>}
          />
        )}
      </aside>

      <section className="chat-thread">
        <header className="thread-header">
          <div>
            <div className="section-label">CHAT STREAM</div>
            <h1>{activeConversation?.title || "New conversation"}</h1>
          </div>
          <div className="thread-actions">
            <label className="provider-picker">
              <span>PROVIDER</span>
              <select
                value={provider}
                disabled={streaming}
                onChange={(event) => setProvider(event.target.value)}
                aria-label="Inference provider"
              >
                {(providers.data || []).map((item) => (
                  <option key={item.id} value={item.id} disabled={!item.enabled}>
                    {item.label}{item.enabled ? "" : " (not configured)"}
                  </option>
                ))}
              </select>
            </label>
            {(conversationId || streaming) && !cancelled && (
              <button type="button" className="ghost-button cancel-button" onClick={() => void cancelActiveConversation()}>
                <Square size={12} /> Cancel
              </button>
            )}
          </div>
        </header>

        <div className="messages">
          {messages.length === 0 ? (
            <EmptyState title="No messages yet. Start a traced conversation." hint="Every response generates observable inference telemetry." />
          ) : messages.map((message, index) => {
            const currentStream = streaming && index === messages.length - 1 && message.role === "assistant";
            return (
              <article key={message.id} className={`message ${message.role}`}>
                <div className="message-content">
                  {message.content}
                  {currentStream && <span className="stream-cursor">&#9474;</span>}
                </div>
                {message.role === "assistant" && (message.total_tokens !== null || message.latency_ms !== null) && (
                  <div className="message-telemetry">
                    {message.provider ? `${message.provider} \u00b7 ` : ""}
                    {message.total_tokens !== null ? `${formatNumber(message.total_tokens)} tokens` : "tokens pending"}
                    {" \u00b7 "}
                    {message.latency_ms !== null ? `${formatNumber(message.latency_ms)}ms` : "latency pending"}
                  </div>
                )}
              </article>
            );
          })}
          {error && <div className="chat-error">&#9888; {error}</div>}
        </div>

        {cancelled ? (
          <div className="cancelled-composer">
            <span>&#8855; Conversation cancelled</span>
            <button type="button" className="ghost-button" onClick={startNew}>Start New</button>
          </div>
        ) : (
          <div className="composer">
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void sendMessage();
                }
              }}
              placeholder="Send a message to generate an inference trace..."
              aria-label="Message"
            />
            <button type="button" className={draft.trim() ? "ready" : ""} disabled={streaming || !draft.trim() || !provider} onClick={() => void sendMessage()} aria-label="Send message">
              <ArrowUp size={18} />
            </button>
          </div>
        )}
      </section>
    </div>
  );
}
