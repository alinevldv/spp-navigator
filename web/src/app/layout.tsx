import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppShell } from "@/components/AppShell";
import { EngineGate } from "@/components/EngineGate";
import { ExplanationsProvider } from "@/lib/explanations";
import { SettingsProvider } from "@/lib/settings";
import "./globals.css";

export const metadata: Metadata = {
  title: "SPP Navigator",
  description: "EU Shortage Prevention Plans scored with EMA's rules. Fictional data. Not for regulatory use.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <EngineGate>
          <SettingsProvider>
            <ExplanationsProvider>
              <AppShell>{children}</AppShell>
            </ExplanationsProvider>
          </SettingsProvider>
        </EngineGate>
      </body>
    </html>
  );
}
