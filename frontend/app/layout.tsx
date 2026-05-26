import type { Metadata } from "next";
import { DM_Mono, Newsreader, Syne_Mono } from "next/font/google";
import "./globals.css";
import { AppShell } from "@/components/app-shell";
import { QueryProvider } from "@/components/query-provider";

const chromeFont = DM_Mono({ subsets: ["latin"], weight: ["300", "400", "500"], variable: "--font-chrome" });
const displayFont = Syne_Mono({ subsets: ["latin"], weight: "400", variable: "--font-display" });
const proseFont = Newsreader({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-prose",
  adjustFontFallback: false
});

export const metadata: Metadata = {
  title: "Blackbox Ledger \u00b7 Chat",
  description: "Lightweight LLM inference observability platform",
  icons: { icon: "/icon.svg" }
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className={`${chromeFont.variable} ${displayFont.variable} ${proseFont.variable}`}>
        <QueryProvider>
          <AppShell>{children}</AppShell>
        </QueryProvider>
      </body>
    </html>
  );
}
