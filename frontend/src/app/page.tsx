import SystemStatus from "@/components/system-status";
import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto max-w-2xl px-6 py-20">
      <h1 className="text-4xl font-semibold tracking-tight">LeadRank</h1>
      <nav
        aria-label="Account"
        className="mt-6 flex gap-5 text-teal-800 underline"
      >
        <Link href="/sign-in">Sign in</Link>
        <Link href="/sign-up">Create account</Link>
        <Link href="/account">Your account</Link>
        <Link href="/campaigns">Campaigns</Link>
      </nav>
      <SystemStatus />
    </main>
  );
}
