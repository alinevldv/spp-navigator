"use client";
// The "i" icon: shows what a flag or class means. Opens on hover, keyboard focus or tap.
import { useEffect, useId, useRef, useState } from "react";
import { useExplanation } from "@/lib/explanations";

export function Info({ k }: { k: string }) {
  const e = useExplanation(k);
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);
  // Fixed to the window (not the table), so a scrolling table cannot cut the text off.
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
        className="info-i"
        aria-label={e ? `About ${e.title}` : "About this"}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={(ev) => (ev.stopPropagation(), open ? setOpen(false) : show())}
        onFocus={show}
        onBlur={() => setOpen(false)}
      >
        i
      </button>
      {open && e && (
        <span className="info-tip" role="tooltip" id={id} style={pos}>
          <b>{e.title}</b>
          <span>{e.text}</span>
          <em>{e.source}</em>
        </span>
      )}
    </span>
  );
}
