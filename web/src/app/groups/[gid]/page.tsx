import { ProductPage } from "./ProductPage";

/** The GitHub Pages version is fixed files, so product pages are made ahead: G01 to G99. Any other ID
 * is handled by app/not-found.tsx. Elsewhere the server makes the page when it is asked for. */
export function generateStaticParams() {
  if (process.env.NEXT_PUBLIC_ENGINE !== "browser") return [];
  return Array.from({ length: 99 }, (_, i) => ({ gid: `G${String(i + 1).padStart(2, "0")}` }));
}

export default async function Page({ params }: { params: Promise<{ gid: string }> }) {
  return <ProductPage gid={decodeURIComponent((await params).gid)} />;
}
