"use client";

import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { truncate } from "@/lib/utils";
import type { PaperDocument } from "@/types/api";

const AXIS = { fontSize: 11, fill: "var(--muted-foreground)" };

function ChartCard({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <figure className="rounded-lg border bg-card p-3.5">
      <figcaption className="mb-2">
        <p className="text-sm font-medium">{title}</p>
        <p className="text-xs text-muted-foreground">{subtitle}</p>
      </figcaption>
      <div className="h-44">{children}</div>
    </figure>
  );
}

const tooltipStyle = {
  contentStyle: {
    background: "var(--popover)",
    border: "1px solid var(--border)",
    borderRadius: 8,
    fontSize: 12,
    color: "var(--popover-foreground)",
  },
  cursor: { fill: "var(--accent)" },
};

export function buildAnalytics(docs: PaperDocument[]) {
  const ready = docs.filter((d) => d.status === "ready");
  const byYear = new Map<number, number>();
  const keywords = new Map<string, number>();
  for (const d of ready) {
    if (d.year) byYear.set(d.year, (byYear.get(d.year) ?? 0) + 1);
    for (const k of new Set(d.keywords.map((x) => x.toLowerCase().trim()).filter(Boolean))) keywords.set(k, (keywords.get(k) ?? 0) + 1);
  }
  return {
    chunks: ready.map((d) => ({ name: truncate(d.title, 20), chunks: d.num_chunks })).sort((a, b) => b.chunks - a.chunks).slice(0, 8),
    years: [...byYear.entries()].sort((a, b) => a[0] - b[0]).map(([year, papers]) => ({ year: String(year), papers })),
    keywords: [...keywords.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 8).map(([name, papers]) => ({ name, papers })),
  };
}

export function Analytics({ documents }: { documents: PaperDocument[] }) {
  const data = useMemo(() => buildAnalytics(documents), [documents]);
  if (!data.chunks.length) return null;

  return (
    <div className="grid gap-3 lg:grid-cols-3">
      <ChartCard title="Chunks per paper" subtitle="Retrievable passages in the index">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data.chunks} layout="vertical" margin={{ left: 0, right: 8, top: 0, bottom: 0 }}>
            <CartesianGrid horizontal={false} stroke="var(--border)" />
            <XAxis type="number" tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
            <YAxis type="category" dataKey="name" width={112} tick={AXIS} axisLine={false} tickLine={false} />
            <Tooltip {...tooltipStyle} />
            <Bar dataKey="chunks" fill="var(--chart-1)" radius={[0, 3, 3, 0]} barSize={10} />
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>
      <ChartCard title="Papers by year" subtitle="Publication year extracted from each PDF">
        {data.years.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.years} margin={{ left: -20, right: 4, top: 4, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--border)" />
              <XAxis dataKey="year" tick={AXIS} axisLine={false} tickLine={false} />
              <YAxis tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip {...tooltipStyle} />
              <Bar dataKey="papers" fill="var(--chart-2)" radius={[3, 3, 0, 0]} maxBarSize={28} />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p className="pt-8 text-center text-xs text-muted-foreground">No publication years detected.</p>
        )}
      </ChartCard>
      <ChartCard title="Common keywords" subtitle="Number of papers sharing a keyword">
        {data.keywords.length ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.keywords} layout="vertical" margin={{ left: 0, right: 8, top: 0, bottom: 0 }}>
              <CartesianGrid horizontal={false} stroke="var(--border)" />
              <XAxis type="number" tick={AXIS} axisLine={false} tickLine={false} allowDecimals={false} />
              <YAxis type="category" dataKey="name" width={112} tick={AXIS} axisLine={false} tickLine={false} />
              <Tooltip {...tooltipStyle} />
              <Bar dataKey="papers" fill="var(--chart-3)" radius={[0, 3, 3, 0]} barSize={10} />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <p className="pt-8 text-center text-xs text-muted-foreground">No keywords extracted.</p>
        )}
      </ChartCard>
    </div>
  );
}
