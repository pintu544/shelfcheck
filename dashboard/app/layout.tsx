import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ShelfCheck — Warehouse Shelf Audit",
  description:
    "An SO-101 arm counts cartons on a simulated shelf; the dashboard flags stock mismatches for human approval.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
