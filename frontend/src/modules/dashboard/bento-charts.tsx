"use client";

import React, { useMemo, useState } from "react";
import { cn } from "@/lib/utils";

export function BentoTile({
  children,
  variant = "default",
  className,
}: {
  children: React.ReactNode;
  variant?: "default" | "hero";
  className?: string;
}) {
  return (
    <section
      className={cn(
        "bento-tile p-5 sm:p-6 flex flex-col justify-between",
        variant === "hero" && "bento-tile-hero",
        className
      )}
    >
      {children}
    </section>
  );
}

function ChartLoading({
  label,
  className,
  style,
}: {
  label: string;
  className: string;
  style?: React.CSSProperties;
}) {
  return (
    <div
      role="status"
      aria-label={label}
      style={style}
      className={cn(
        "animate-pulse rounded-xl bg-gradient-to-r from-muted/30 via-muted/60 to-muted/30",
        className
      )}
    />
  );
}

export function DeltaPill({
  value,
  positive = true,
}: {
  value: string;
  positive?: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-mono-tabular text-[11px] font-medium border ${
        positive
          ? "bg-emerald-400/10 text-emerald-400 border-emerald-400/20"
          : "bg-rose-400/10 text-rose-400 border-rose-400/20"
      }`}
    >
      <svg
        width="10"
        height="10"
        viewBox="0 0 12 12"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        className={positive ? "" : "scale-y-[-1]"}
      >
        <path d="M1.5 8.5L4.5 5.5L6.8 7.5L10.5 3.5" />
        <path d="M7.5 3.5H10.5V6.5" />
      </svg>
      <span>{value}</span>
    </span>
  );
}

function catmullRomToBezierPath(pts: { x: number; y: number }[], tension = 0.55): string {
  if (pts.length === 0) return "";
  if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const cp1x = p1.x + ((p2.x - p0.x) / 6) * tension * 2;
    const cp1y = p1.y + ((p2.y - p0.y) / 6) * tension * 2;
    const cp2x = p2.x - ((p3.x - p1.x) / 6) * tension * 2;
    const cp2y = p2.y - ((p3.y - p1.y) / 6) * tension * 2;
    d += ` C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${p2.x.toFixed(1)} ${p2.y.toFixed(1)}`;
  }
  return d;
}

export interface LineSeriesPoint {
  label: string;
  value: number;
}

export function SmoothHeroLineChart({
  points,
  unitLabel = "staff",
  loading = false,
}: {
  points: LineSeriesPoint[];
  unitLabel?: string;
  loading?: boolean;
}) {
  const VIEW_W = 640;
  const VIEW_H = 248;
  const TOP_Y = 26;
  const BASE_Y = 212;

  const safePoints = useMemo(
    () => (points.length >= 2 ? points : [{ label: "Start", value: 0 }, { label: "Now", value: points[0]?.value ?? 0 }]),
    [points]
  );

  const maxVal = useMemo(() => {
    const peak = Math.max(...safePoints.map((p) => p.value), 1);
    return Math.ceil(peak * 1.25);
  }, [safePoints]);

  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);
  const defaultIdx = Math.max(0, safePoints.length - 2);
  const activeIdx =
    hoveredIdx !== null && hoveredIdx < safePoints.length ? hoveredIdx : defaultIdx;

  const coords = useMemo(() => {
    const n = safePoints.length;
    const plotH = BASE_Y - TOP_Y;
    return safePoints.map((pt, idx) => {
      const x = n === 1 ? 0 : (idx / (n - 1)) * VIEW_W;
      const ratio = Math.min(1, Math.max(0, pt.value / maxVal));
      const y = BASE_Y - ratio * plotH;
      return { ...pt, x, y };
    });
  }, [safePoints, maxVal]);

  const linePath = useMemo(() => catmullRomToBezierPath(coords, 0.55), [coords]);
  const areaPath = useMemo(() => {
    if (coords.length === 0) return "";
    return `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${BASE_Y} L ${coords[0].x.toFixed(1)} ${BASE_Y} Z`;
  }, [coords, linePath]);

  const activePoint = coords[activeIdx] || coords[0];
  const gridLevels = [0, 0.333, 0.666, 1].map((r) => TOP_Y + r * (BASE_Y - TOP_Y));
  const yTickLabels = [
    `${maxVal}`,
    `${Math.round(maxVal * 0.66)}`,
    `${Math.round(maxVal * 0.33)}`,
    "0",
  ];

  const markerLeftPct = (activePoint.x / VIEW_W) * 100;
  const markerTopPct = (activePoint.y / VIEW_H) * 100;

  if (loading) {
    return (
      <ChartLoading
        label="Loading workforce chart"
        className="mt-1 w-full"
        style={{ aspectRatio: `${VIEW_W} / ${VIEW_H}` }}
      />
    );
  }

  return (
    <div className="relative w-full mt-1 select-none">
      {/* Anchored Tooltip Chip centered ABOVE marker with 1px connector stem */}
      <div
        className="pointer-events-none absolute z-10 flex flex-col items-center -translate-y-full"
        style={{ left: `${markerLeftPct}%`, top: `${markerTopPct}%` }}
      >
        <div className="-translate-x-[68%] sm:-translate-x-1/2 whitespace-nowrap rounded-lg bg-background/95 border border-border px-2.5 py-1 font-mono-tabular text-[11px] font-medium text-foreground shadow-lg">
          {activePoint.label} · {activePoint.value} {unitLabel}
        </div>
        <div className="h-4 w-px bg-primary/75" />
      </div>

      <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} className="w-full h-auto overflow-visible">
        <defs>
          <linearGradient id="nexusFuchsiaArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="hsl(var(--primary))" stopOpacity="0.32" />
            <stop offset="75%" stopColor="hsl(var(--primary))" stopOpacity="0.06" />
            <stop offset="100%" stopColor="hsl(var(--primary))" stopOpacity="0" />
          </linearGradient>
          <filter id="nexusLineGlow" x="-10%" y="-20%" width="120%" height="140%">
            <feDropShadow dx="0" dy="0" stdDeviation="3" floodColor="hsl(var(--primary))" floodOpacity="0.45" />
          </filter>
        </defs>

        {gridLevels.map((y, idx) => (
          <g key={idx}>
            <line x1={0} y1={y} x2={VIEW_W} y2={y} stroke="#262a35" strokeOpacity="0.7" strokeWidth="1" />
            <text
              x={10}
              y={y - 6}
              textAnchor="start"
              fill="#6b7180"
              fontSize="10.5"
              fontFamily="IBM Plex Mono, monospace"
            >
              {yTickLabels[idx]}
            </text>
          </g>
        ))}

        <path d={areaPath} fill="url(#nexusFuchsiaArea)" />
        <path
          d={linePath}
          fill="none"
          stroke="hsl(var(--primary))"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
          filter="url(#nexusLineGlow)"
        />

        {coords.map((pt, idx) => (
          <circle
            key={`${pt.label}-${idx}`}
            cx={pt.x}
            cy={pt.y}
            r="14"
            fill="transparent"
            className="cursor-pointer"
            onMouseEnter={() => setHoveredIdx(idx)}
            onClick={() => setHoveredIdx(idx)}
          />
        ))}

        <circle cx={activePoint.x} cy={activePoint.y} r="6.5" fill="hsl(var(--card))" stroke="hsl(var(--primary))" strokeWidth="2.2" />
        <circle cx={activePoint.x} cy={activePoint.y} r="2.2" fill="hsl(var(--primary))" />

        {coords.map((pt, idx) => {
          const isFirst = idx === 0;
          const isLast = idx === coords.length - 1;
          return (
            <text
              key={`${pt.label}-tick-${idx}`}
              x={isFirst ? Math.max(24, pt.x) : isLast ? Math.min(VIEW_W - 24, pt.x) : pt.x}
              y={VIEW_H - 8}
              textAnchor="middle"
              fill="#6b7180"
              fontSize="10.5"
              fontFamily="IBM Plex Mono, monospace"
            >
              {pt.label}
            </text>
          );
        })}
      </svg>
    </div>
  );
}

export function TealLineSparkline({
  values,
  loading = false,
}: {
  values: number[];
  loading?: boolean;
}) {
  const safe = values.length >= 2 ? values : [0, values[0] ?? 1];
  const polyline = useMemo(() => {
    const w = 240;
    const h = 50;
    const min = Math.min(...safe);
    const max = Math.max(...safe);
    const span = Math.max(1, max - min);
    return safe
      .map((v, i) => {
        const x = (i / (safe.length - 1)) * w;
        const y = h - 6 - ((v - min) / span) * (h - 14);
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  }, [safe]);

  if (loading) {
    return <ChartLoading label="Loading activity chart" className="h-11 w-full" />;
  }

  return (
    <svg viewBox="0 0 240 50" className="w-full h-11 overflow-visible">
      <defs>
        <filter id="nexusTealGlow" x="-10%" y="-25%" width="120%" height="150%">
          <feDropShadow dx="0" dy="0" stdDeviation="2.5" floodColor="#2dd4bf" floodOpacity="0.4" />
        </filter>
      </defs>
      <polyline
        fill="none"
        stroke="#2dd4bf"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
        filter="url(#nexusTealGlow)"
        points={polyline}
      />
    </svg>
  );
}

export function AmberMicroBars({
  values,
  loading = false,
}: {
  values: number[];
  loading?: boolean;
}) {
  const bars = values.length >= 2 ? values : [1, 1, 2, 2, 3, 2, 4];
  const maxBar = Math.max(...bars, 1);

  if (loading) {
    return <ChartLoading label="Loading hiring chart" className="h-11 w-full" />;
  }

  return (
    <svg viewBox="0 0 240 50" className="w-full h-11">
      {bars.map((val, idx) => {
        const count = bars.length;
        const gap = 5;
        const barW = (240 - gap * (count - 1)) / count;
        const x = idx * (barW + gap);
        const height = Math.max(8, (val / maxBar) * 42);
        const y = 48 - height;
        const isFinal = idx === count - 1;
        return (
          <rect
            key={idx}
            x={x}
            y={y}
            width={barW}
            height={height}
            rx="3"
            fill="#f5b544"
            fillOpacity={isFinal ? 1 : 0.28 + idx * 0.04}
          />
        );
      })}
    </svg>
  );
}

export function GoalProgressRing({
  percent,
  label,
  subValue,
  loading = false,
}: {
  percent: number;
  label: string;
  subValue: string;
  loading?: boolean;
}) {
  const radius = 50;
  const circumference = 2 * Math.PI * radius;
  const arcLength = (Math.min(100, Math.max(0, percent)) / 100) * circumference;

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-2">
        <ChartLoading label={`Loading ${label} chart`} className="h-[124px] w-[124px] rounded-full" />
        <ChartLoading label={`Loading ${label} summary`} className="h-4 w-28" />
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center text-center justify-center gap-3 py-2">
      <div className="relative flex items-center justify-center w-[124px] h-[124px]">
        <svg viewBox="0 0 124 124" className="w-full h-full -rotate-90">
          <circle cx="62" cy="62" r={radius} fill="none" stroke="#262a35" strokeWidth="11" />
          <circle
            cx="62"
            cy="62"
            r={radius}
            fill="none"
            stroke="hsl(var(--primary))"
            strokeWidth="11"
            strokeLinecap="round"
            strokeDasharray={`${arcLength} ${circumference}`}
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="font-mono-tabular text-[22px] font-semibold tracking-tight">{percent}%</span>
        </div>
      </div>
      <div className="space-y-1">
        <div className="font-mono-tabular text-[11px] font-medium uppercase tracking-[0.14em] text-muted-foreground">
          {label}
        </div>
        <div className="font-mono-tabular text-base font-semibold">{subValue}</div>
      </div>
    </div>
  );
}

export function InlineTrendLine({
  points,
  positive = true,
  loading = false,
}: {
  points: number[];
  positive?: boolean;
  loading?: boolean;
}) {
  const safe = points.length >= 2 ? points : [1, 2];
  const w = 78;
  const h = 22;
  const min = Math.min(...safe);
  const max = Math.max(...safe);
  const span = Math.max(1, max - min);
  const poly = safe
    .map((v, i) => {
      const x = (i / (safe.length - 1)) * w;
      const y = h - 3 - ((v - min) / span) * (h - 6);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  if (loading) {
    return <ChartLoading label="Loading trend chart" className="ml-auto h-[22px] w-[78px]" />;
  }

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-[78px] h-[22px] ml-auto" aria-hidden="true">
      <polyline
        fill="none"
        stroke={positive ? "#34d399" : "#fb7185"}
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={poly}
      />
    </svg>
  );
}
