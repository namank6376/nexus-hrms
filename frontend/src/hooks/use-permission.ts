import { useEffect, useState } from "react";
import { useAuth } from "@/contexts/auth-context";

export function usePermission(permissionCode: string): boolean {
  const { hasPermission } = useAuth();
  return hasPermission(permissionCode);
}

export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState<T>(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);

  return debounced;
}
