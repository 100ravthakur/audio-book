import Link from "next/link";

export default function NotFound() {
  return (
    <div className="card p-10 text-center">
      <p className="eyebrow">404</p>
      <h1 className="mt-2 text-[24px] font-bold tracking-tight">
        There is nothing at this address
      </h1>
      <p className="mx-auto mt-2 max-w-md text-[13.5px]" style={{ color: "var(--muted)" }}>
        Some parts of the sidebar are not built yet and are marked “soon”.
        Everything that works is below.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link href="/" className="btn btn-accent">Dashboard</Link>
        <Link href="/library" className="btn">My Library</Link>
        <Link href="/learning" className="btn">Continue Learning</Link>
      </div>
    </div>
  );
}
