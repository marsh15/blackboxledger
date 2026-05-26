"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Command, Database, Menu, MessageSquare, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { shortId } from "@/lib/format";
import { RelativeTime, StatusDot } from "@/components/ui";

const routes = [
  { href: "/chat", label: "Chat", icon: MessageSquare },
  { href: "/dashboard", label: "Dashboard", icon: Activity },
  { href: "/logs", label: "Logs", icon: Database }
];

const routeTitles: Record<string, string> = {
  "/chat": "Chat",
  "/dashboard": "Dashboard",
  "/logs": "Logs"
};

export function PixelMark() {
  return (
    <span className="pixel-mark" aria-hidden="true">
      <i /><i /><i /><i /><i /><i /><i />
    </span>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const searchRef = useRef<HTMLInputElement | null>(null);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [term, setTerm] = useState("");
  const feed = useQuery({
    queryKey: ["logs", "feed"],
    queryFn: () => api.logs({ limit: 3 }),
    refetchInterval: 3000
  });
  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: api.conversations,
    staleTime: 3000
  });

  useEffect(() => {
    const page = pathname.startsWith("/logs/") ? "Log Detail" : routeTitles[pathname] || "Chat";
    document.title = `Blackbox Ledger \u00b7 ${page}`;
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((current) => !current);
      }
      if (event.key === "Escape") setPaletteOpen(false);
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);

  useEffect(() => {
    if (paletteOpen) {
      setTerm("");
      window.setTimeout(() => searchRef.current?.focus(), 0);
    }
  }, [paletteOpen]);

  const commands = useMemo(() => {
    const query = term.trim().toLowerCase();
    const pages = routes.map((route) => ({ href: route.href, label: route.label, kind: "PAGE" }));
    const chats = (conversations.data || []).map((conversation) => ({
      href: `/chat?conversation=${conversation.id}`,
      label: conversation.title || "New conversation",
      kind: "CONVERSATION"
    }));
    return [...pages, ...chats].filter((command) => command.label.toLowerCase().includes(query));
  }, [conversations.data, term]);

  return (
    <div className="app-shell">
      <button className="mobile-trigger" type="button" onClick={() => setMobileOpen(true)} aria-label="Open navigation">
        <Menu size={18} />
        <span>BLACKBOX LEDGER</span>
      </button>
      {mobileOpen && <button className="sidebar-scrim" type="button" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
      <aside className={`sidebar ${mobileOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-head">
          <Link href="/chat" className="wordmark">
            <PixelMark />
            <span>BLACKBOX LEDGER</span>
          </Link>
          <button className="mobile-close" type="button" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
            <X size={16} />
          </button>
          <div className="version">v1.0.0 &bull; BETA</div>
        </div>

        <nav className="side-nav" aria-label="Primary navigation">
          {routes.map((route) => {
            const active = pathname === route.href || (route.href === "/logs" && pathname.startsWith("/logs/"));
            const Icon = route.icon;
            return (
              <Link key={route.href} className={active ? "active" : ""} href={route.href}>
                <Icon size={16} />
                {route.label}
              </Link>
            );
          })}
        </nav>

        <button type="button" className="command-trigger" onClick={() => setPaletteOpen(true)}>
          <Command size={14} />
          <span>Jump to...</span>
          <kbd>&#8984; K</kbd>
        </button>

        <section className="live-feed" aria-label="Recent ingestion events">
          <div className="live-title">
            <StatusDot status="success" pulse />
            LIVE INGESTION
          </div>
          {feed.data?.length ? (
            <div className="feed-rows">
              {feed.data.map((log) => (
                <Link href={`/logs/${log.id}`} key={log.id} className="feed-row">
                  <RelativeTime value={log.created_at} />
                  <span>{shortId(log.request_id)}</span>
                  <StatusDot status={log.status} />
                </Link>
              ))}
            </div>
          ) : (
            <div className="feed-empty">{feed.error ? "FEED OFFLINE" : "AWAITING EVENTS"}</div>
          )}
        </section>
      </aside>

      <main className="main-content">
        <div className="page-enter" key={pathname}>{children}</div>
      </main>

      {paletteOpen && (
        <div className="palette-overlay" onMouseDown={() => setPaletteOpen(false)}>
          <section className="command-palette" role="dialog" aria-label="Command palette" onMouseDown={(event) => event.stopPropagation()}>
            <label className="palette-input">
              <Command size={16} />
              <input
                ref={searchRef}
                value={term}
                onChange={(event) => setTerm(event.target.value)}
                placeholder="Jump to a page or conversation..."
              />
            </label>
            <div className="palette-results">
              {commands.length ? commands.map((command) => (
                <button
                  type="button"
                  key={command.href}
                  onClick={() => {
                    setPaletteOpen(false);
                    router.push(command.href);
                  }}
                >
                  <span>{command.label}</span>
                  <small>{command.kind}</small>
                </button>
              )) : <div className="palette-none">No matches</div>}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
