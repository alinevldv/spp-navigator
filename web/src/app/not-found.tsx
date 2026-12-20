"use client";
// Shown for an address without a page of its own. On GitHub Pages that includes two kinds that do
// exist but cannot be made ahead: a supplier's personal link, and products added by the visitor.
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ProductPage } from "./groups/[gid]/ProductPage";
import { SupplierForm } from "./supplier/[token]/SupplierForm";

export default function NotFound() {
  const [, kind, id, ...rest] = usePathname().split("/");
  if (id && rest.length === 0) {
    if (kind === "groups") return <ProductPage gid={decodeURIComponent(id)} />;
    if (kind === "supplier") return <SupplierForm token={id} />;
  }
  return (
    <>
      <h1>Page not found</h1>
      <p>There is no page at this address. <Link href="/">Go to the dashboard</Link></p>
    </>
  );
}
