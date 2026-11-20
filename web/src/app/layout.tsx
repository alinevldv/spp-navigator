import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Sidebar } from "@/components/Sidebar";
import { SubTabs } from "@/components/SubTabs";
import { SearchProvider } from "@/components/Search";
import { TourProvider } from "@/components/Tour";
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
        <SettingsProvider>
          <ExplanationsProvider>
          <TourProvider>
          <SearchProvider>
          <div className="shell">
            <Sidebar />
            <main>
              <div className="banner">
                <b>Fictional data. Not for regulatory use.</b> All companies, sites and figures are invented.
              </div>
              <SubTabs />
              <div className="page">{children}</div>
            </main>
          </div>
          </SearchProvider>
          </TourProvider>
          </ExplanationsProvider>
        </SettingsProvider>
      </body>
    </html>
  );
}
