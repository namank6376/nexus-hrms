export function PageLoader({
  label = "Loading page...",
  fullScreen = false,
  overlay = false,
}: {
  label?: string;
  fullScreen?: boolean;
  overlay?: boolean;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex items-center justify-center ${
        overlay
          ? "fixed inset-0 z-[100] min-h-screen bg-background/80 backdrop-blur-sm"
          : `bg-background ${fullScreen ? "min-h-screen" : "min-h-[40vh]"}`
      }`}
    >
      <div className="space-y-3 text-center">
        <div
          aria-hidden="true"
          className="mx-auto h-9 w-9 animate-spin rounded-full border-2 border-primary/25 border-t-primary shadow-[0_0_18px_hsl(var(--primary)/0.28)]"
        />
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
      </div>
    </div>
  );
}
