"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { session } from "@/lib/api";
import { RankingReturnProvider } from "@/components/ranking-return";
export default function WorkspaceSession({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [identity, setIdentity] = useState<string | null>(null);
  const [message, setMessage] = useState("Checking your session…");
  useEffect(() => {
    let live = true;
    function check() {
      void session()
        .then((user) => {
          if (!live) return;
          if (user.role === "anonymous") {
            setIdentity(null);
            router.replace("/sign-in");
            return;
          }
          setIdentity(user.role + ":" + (user.owner_id ?? "demo"));
          setMessage("");
        })
        .catch(() => {
          if (live) {
            setIdentity(null);
            setMessage("Session check unavailable. Reload to retry.");
          }
        });
    }
    function expired() {
      setIdentity(null);
      router.replace("/sign-in");
    }
    function visible() {
      if (document.visibilityState === "visible") check();
    }
    check();
    window.addEventListener("focus", check);
    window.addEventListener("pageshow", check);
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("leadrank-session-expired", expired);
    return () => {
      live = false;
      window.removeEventListener("focus", check);
      window.removeEventListener("pageshow", check);
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("leadrank-session-expired", expired);
    };
  }, [router]);
  return identity ? (
    <RankingReturnProvider key={identity}>{children}</RankingReturnProvider>
  ) : (
    <main>
      <p role="status">{message}</p>
    </main>
  );
}
