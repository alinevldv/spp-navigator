import type { Metadata } from "next";
import type { ReactNode } from "react";
import { Sidebar } from "@/components/Sidebar";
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
          <div className="shell">
            <Sidebar />
            <main>
              <div className="banner">
                <b>Fictional data. Not for regulatory use.</b> All companies, sites and figures are invented.
              </div>
              {children}
            </main>
          </div>
        </SettingsProvider>
      </body>
    </html>
  );
}
