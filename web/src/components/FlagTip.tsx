"use client";
// A small white warning flag with an explanation on hover, keyboard focus or tap (dashboard, "near
// the threshold"). Shows this product's own reasons first, then the short explanation and "Learn more".
import { useId } from "react";
import { TipContent, useHoverTip } from "./Info";

export function FlagTip({ title, lines, k }: { title: string; lines: string[]; k: string }) {
  const { open, pos, show, wrapper } = useHoverTip();
  const id = useId();
  return (
    <span className="info" {...wrapper}>
      <button
        type="button"
        className="flag-tip"
        aria-label={`${title}: ${lines.join("; ")}`}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={(ev) => (ev.stopPropagation(), show())}
        onFocus={show}
      >
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
          <path d="M3 1.5v13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          <path d="M3.8 2.2h8.6l-2 3 2 3H3.8z" fill="#fff" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
        </svg>
      </button>
      {open && (
        <span className="info-tip" role="tooltip" id={id} style={pos} onClick={(ev) => ev.stopPropagation()}>
          <TipContent k={k} title={title}>
            {lines.length > 0 && <span>{lines.map((l) => `• ${l}`).join("\n")}</span>}
          </TipContent>
        </span>
      )}
    </span>
  );
}
