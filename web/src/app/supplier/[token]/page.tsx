import { SupplierForm } from "./SupplierForm";

/** Personal links cannot be made ahead, so on GitHub Pages app/not-found.tsx shows them; the one
 * placeholder is there because Next.js wants at least one page for a fixed-file build. */
export function generateStaticParams() {
  return process.env.NEXT_PUBLIC_ENGINE === "browser" ? [{ token: "link" }] : [];
}

export default async function Page({ params }: { params: Promise<{ token: string }> }) {
  return <SupplierForm token={(await params).token} />;
}
