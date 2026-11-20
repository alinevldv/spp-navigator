"use client";
// The sub-tab bar of the current section (step 25).
import Link from "next/link";
import { usePathname } from "next/navigation";
import { isActive, sectionFor } from "@/lib/sections";

export function SubTabs() {
  const path = usePathname();
  const section = sectionFor(path);
  return (
    <nav className="subtabs" data-tour="subtabs" aria-label={`${section.label} sub-tabs`}>
      <span className="subtabs-section">{section.label}</span>
      {section.tabs.map((t) => (
        <Link key={t.href} href={t.href} className={isActive(t, path) ? "on" : ""} aria-current={isActive(t, path) ? "page" : undefined}>
          {t.label}
        </Link>
      ))}
    </nav>
  );
}
