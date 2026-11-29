"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

type Item = { href: string; label: string; icon: string; ready?: boolean };

const MAIN: Item[] = [
  { href: "/", label: "Dashboard", icon: "◴", ready: true },
  { href: "/library", label: "My Library", icon: "▤", ready: true },
  { href: "/learning", label: "Continue Learning", icon: "▸", ready: true },
];

// Not built yet. Shown so the shape of the product is visible, but inert —
// a link that 404s is worse than a label that says "soon".
const STUDY: Item[] = [
  { href: "/quizzes", label: "Quizzes", icon: "◎" },
  { href: "/history", label: "Learning History", icon: "◷" },
  { href: "/notes", label: "Notes & Bookmarks", icon: "✎" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export default function Sidebar() {
  const path = usePathname();
  const active = (href: string) =>
    href === "/" ? path === "/" : path.startsWith(href);

  const row = (i: Item, compact = false) =>
    i.ready ? (
      <Link
        key={i.href}
        href={i.href}
        className={`nav-item ${compact ? "flex-col gap-1 px-3 py-2 text-[10.5px]" : ""}`}
        data-active={active(i.href)}
      >
        <span className={compact ? "text-[15px] leading-none opacity-80" : "w-4 text-center opacity-70"}>
          {i.icon}
        </span>
        {compact ? i.label.split(" ")[0] : i.label}
      </Link>
    ) : (
      <span key={i.href} className="nav-item cursor-default opacity-40" title="Not built yet">
        <span className="w-4 text-center opacity-70">{i.icon}</span>
        {i.label}
        <span className="ml-auto text-[10px] uppercase tracking-wider">soon</span>
      </span>
    );

  return (
    <>
      {/* On a phone the sidebar is a bar along the bottom, where a thumb is. */}
      <nav className="card fixed inset-x-3 bottom-3 z-50 flex justify-around p-2 md:hidden">
        {MAIN.map((i) => row(i, true))}
      </nav>

      <aside className="card sticky top-5 hidden h-[calc(100vh-56px)] w-[248px] shrink-0 flex-col p-5 md:flex">
        <div className="mb-8 flex items-center gap-3 px-1">
          <div
            className="grid h-10 w-10 place-items-center rounded-[13px] text-lg font-bold text-white"
            style={{ background: "linear-gradient(135deg,#eb9a6d,#c9663a)" }}
          >
            Y
          </div>
          <span className="text-[17px] font-bold tracking-tight">Your Voice</span>
        </div>

        <p className="eyebrow mb-2 px-2">Main Menu</p>
        <nav className="mb-7 flex flex-col gap-1">{MAIN.map((i) => row(i))}</nav>

        <p className="eyebrow mb-2 px-2">Study</p>
        <nav className="flex flex-col gap-1">{STUDY.map((i) => row(i))}</nav>

        <div className="mt-auto rounded-[18px] p-4" style={{ background: "var(--accent-soft)" }}>
          <p className="text-[13px] font-semibold" style={{ color: "var(--accent-deep)" }}>
            Running free
          </p>
          <p className="mt-1 text-[12px] leading-snug" style={{ color: "var(--ink-2)" }}>
            Free model, free database. With no key at all, lessons still run
            offline — just bluntly.
          </p>
        </div>
      </aside>
    </>
  );
}
