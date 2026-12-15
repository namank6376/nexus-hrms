"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/auth-context";

export default function HomePage() {
  const router = useRouter();
  const { context, loading } = useAuth();

  useEffect(() => {
    if (!loading) {
      router.replace(context ? "/overview" : "/login");
    }
  }, [context, loading, router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-background">
      <div className="text-sm text-muted-foreground">Loading NEXUS HRMS...</div>
    </div>
  );
}
