"use client";
// The "i" icon: a short explanation of a flag, class or term, with "Learn more" to its entry on the
// compendium page (full text, the rule it comes from and EMA's reference). Opens on hover, keyboard
// focus or tap; stays open while the pointer or focus is on the icon or the tip, so the link can be used.
import Link from "next/link";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { useExplanation } from "@/lib/explanations";

/** Open/close behaviour shared by the "i" and the dashboard's warning flag. */
export function useHoverTip() {
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const ref = useRef<HTMLSpanElement>(null);
  const timer = useRef<number | null>(null);
  const cancelClose = () => {
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = null;
  };
  const show = () => {
    cancelClose();
    const r = ref.current?.getBoundingClientRect();
    if (r) setPos({ top: r.bottom + 4, left: Math.max(8, Math.min(r.left - 12, window.innerWidth - 356)) });
    setOpen(true);
  };
  // A short delay, so the pointer can move from the icon onto the tip and its link.
  const closeSoon = () => {
    cancelClose();
    timer.current = window.setTimeout(() => setOpen(false), 250);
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
  useEffect(() => cancelClose, []);
  const wrapper = {
    ref,
    onMouseEnter: show,
    onMouseLeave: closeSoon,
    // Keep it open while focus moves from the icon to the "Learn more" link inside the tip.
    onBlur: (ev: React.FocusEvent) => {
      if (!ref.current?.contains(ev.relatedTarget as Node)) setOpen(false);
    },
  };
  return { open, pos, show, wrapper };
}

/** The tip's content: title, extra lines, the short text and "Learn more". */
export function TipContent({ k, title, children }: { k: string; title?: string; children?: ReactNode }) {
  const e = useExplanation(k);
  return (
    <>
      <b>{title ?? e?.title}</b>
      {children}
      {e && <span>{e.short}</span>}
      {e && (
        <Link href={`/compendium#${k}`} className="tip-more" onClick={(ev) => ev.stopPropagation()}>
          Learn more →
        </Link>
      )}
    </>
  );
}

export function Info({ k }: { k: string }) {
  const e = useExplanation(k);
  const { open, pos, show, wrapper } = useHoverTip();
  const id = useId();
  return (
    <span className="info" {...wrapper}>
      <button
        type="button"
        className="info-i"
        aria-label={e ? `About ${e.title}` : "About this"}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={(ev) => (ev.stopPropagation(), show())}
        onFocus={show}
      >
        i
      </button>
      {open && e && (
        <span className="info-tip" role="tooltip" id={id} style={pos} onClick={(ev) => ev.stopPropagation()}>
          <TipContent k={k} />
        </span>
      )}
    </span>
  );
}
