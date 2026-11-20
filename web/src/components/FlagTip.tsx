"use client";
// A small white warning flag with an explanation on hover, keyboard focus or tap (dashboard, "near
// the threshold"). Shows this product's own reasons first, then the general explanation.
import { useEffect, useId, useRef, useState } from "react";
import { useExplanation } from "@/lib/explanations";

export function FlagTip({ title, lines, k }: { title: string; lines: string[]; k: string }) {
  const e = useExplanation(k);
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);
  const show = () => {
    const r = ref.current?.getBoundingClientRect();
    if (r) setPos({ top: r.bottom + 6, left: Math.max(8, Math.min(r.left - 12, window.innerWidth - 356)) });
    setOpen(true);
  };
  useEffect(() => {
    if (!open) return;
    const close = (ev: MouseEvent | KeyboardEvent) => {
      if (ev instanceof KeyboardEvent ? ev.key === "Escape" : !ref.current?.contains(ev.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  return (
    <span className="info" ref={ref} onMouseEnter={show} onMouseLeave={() => setOpen(false)}>
      <button
        type="button"
        className="flag-tip"
        aria-label={`${title}: ${lines.join("; ")}`}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={(ev) => (ev.stopPropagation(), show())}
        onFocus={show}
        onBlur={() => setOpen(false)}
      >
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <path d="M3 1.5v13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          <path d="M3.8 2.2h8.6l-2 3 2 3H3.8z" fill="#fff" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <span className="info-tip" role="tooltip" id={id} style={pos}>
          <b>{title}</b>
          {lines.length > 0 && <span>{lines.map((l) => `• ${l}`).join("\n")}</span>}
          {e && <span>{e.text}</span>}
          {e && <em>{e.source}</em>}
        </span>
      )}
    </span>
  );
}
