"use client";
// A link to a file made by the API. On GitHub Pages there is no address to download from, so there
// the file is made by the engine in the browser and then saved.
import { useState, type ReactNode } from "react";
import { API_URL, apiFetch } from "@/lib/api";
import { IN_BROWSER } from "@/lib/engine";

async function saveFile(path: string) {
  const answer = await apiFetch(`${API_URL}${path}`);
  if (!answer.ok) throw new Error("The file could not be made.");
  const named = /filename="?([^";]+)"?/.exec(answer.headers.get("content-disposition") ?? "");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await answer.blob());
  link.download = named?.[1] ?? "download";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

/** `path`: the API path of the file, with its query. */
export function DownloadLink({ path, className, children }: { path: string; className?: string; children: ReactNode }) {
  const [problem, setProblem] = useState("");
  if (!IN_BROWSER) return <a className={className} href={`${API_URL}${path}`} download>{children}</a>;
  return (
    <>
      <a
        className={className}
        href="#"
        onClick={(e) => {
          e.preventDefault();
          setProblem("");
          saveFile(path).catch((error: Error) => setProblem(error.message));
        }}
      >
        {children}
      </a>
      {problem && <span role="alert" className="small"> {problem}</span>}
    </>
  );
}
