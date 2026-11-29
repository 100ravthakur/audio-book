import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

export const metadata: Metadata = {
  title: "Your Voice — read, listen, understand",
  description:
    "Read anything. Listen to it naturally. Ask when a passage does not land.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="mx-auto flex min-h-screen max-w-[1500px] gap-6 p-4 md:p-5 lg:p-7">
          <Sidebar />
          {/* bottom padding clears the phone nav bar */}
          <main className="min-w-0 flex-1 pb-28 md:pb-10">{children}</main>
        </div>
      </body>
    </html>
  );
}
