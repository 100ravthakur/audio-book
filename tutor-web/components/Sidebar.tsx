"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const MAIN = [
  { href: "/", label: "Dashboard", icon: "◴" },
  { href: "/library", label: "My Library", icon: "▤" },
  { href: "/learning", label: "Continue Learning", icon: "▸" },
];

const STUDY = [
  { href: "/quizzes", label: "Quizzes", icon: "◎" },
  { href: "/history", label: "Learning History", icon: "◷" },
  { href: "/notes", label: "Notes & Bookmarks", icon: "✎" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export default function Sidebar() {
  const path = usePathname();
  const active = (href: string) =>
    href === "/" ? path === "/" : path.startsWith(href);

  return (
    <>
    {/* On a phone the sidebar is a bar along the bottom, where a thumb is. */}
    <nav className="card fixed inset-x-3 bottom-3 z-50 flex justify-around p-2 md:hidden">
      {[...MAIN, STUDY[0]].map((i) => (
        <Link key={i.href} href={i.href} data-active={active(i.href)}
              className="nav-item flex-col gap-1 px-3 py-2 text-[10.5px]">
          <span className="text-[15px] leading-none opacity-80">{i.icon}</span>
          {i.label.split(" ")[0]}
        </Link>
      ))}
    </nav>

    <aside className="card sticky top-5 hidden h-[calc(100vh-56px)] w-[248px] shrink-0 flex-col p-5 md:flex">
      <div className="mb-8 flex items-center gap-3 px-1">
        <div
          className="grid h-10 w-10 place-items-center rounded-[13px] text-lg font-bold text-white"
          style={{ background: "linear-gradient(135deg,#eb9a6d,#c9663a)" }}
        >
          L
        </div>
        <span className="text-[17px] font-bold tracking-tight">LearnOS</span>
      </div>

      <p className="eyebrow mb-2 px-2">Main Menu</p>
      <nav className="mb-7 flex flex-col gap-1">
        {MAIN.map((i) => (
          <Link key={i.href} href={i.href} className="nav-item" data-active={active(i.href)}>
            <span className="w-4 text-center opacity-70">{i.icon}</span>
            {i.label}
          </Link>
        ))}
      </nav>

      <p className="eyebrow mb-2 px-2">Study</p>
      <nav className="flex flex-col gap-1">
        {STUDY.map((i) => (
          <Link key={i.href} href={i.href} className="nav-item" data-active={active(i.href)}>
            <span className="w-4 text-center opacity-70">{i.icon}</span>
            {i.label}
          </Link>
        ))}
      </nav>

      <div className="mt-auto rounded-[18px] p-4" style={{ background: "var(--accent-soft)" }}>
        <p className="text-[13px] font-semibold" style={{ color: "var(--accent-deep)" }}>
          Running free
        </p>
        <p className="mt-1 text-[12px] leading-snug" style={{ color: "var(--ink-2)" }}>
          No key connected? Lessons still run offline, just bluntly.
        </p>
      </div>
    </aside>
    </>
  );
}
