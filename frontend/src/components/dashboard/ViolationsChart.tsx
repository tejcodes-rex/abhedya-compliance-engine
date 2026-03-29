"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import type { Violation } from "@/types";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#ef4444",
  high: "#f59e0b",
  medium: "#eab308",
  low: "#22c55e",
  info: "#3b82f6",
};

interface ViolationsChartProps {
  violations: Violation[];
}

export function ViolationsChart({ violations }: ViolationsChartProps) {
  // By type
  const typeCounts: Record<string, number> = {};
  violations.forEach((v) => {
    typeCounts[v.violation_type] = (typeCounts[v.violation_type] || 0) + 1;
  });
  const typeData = Object.entries(typeCounts)
    .map(([name, count]) => ({ name: name.replace(/ /g, "\n"), fullName: name, count }))
    .sort((a, b) => b.count - a.count);

  // By severity
  const sevCounts: Record<string, number> = {};
  violations.forEach((v) => {
    sevCounts[v.severity] = (sevCounts[v.severity] || 0) + 1;
  });
  const sevData = Object.entries(sevCounts).map(([name, value]) => ({ name, value }));

  return (
    <div className="grid gap-4 lg:grid-cols-5">
      <Card className="lg:col-span-3 border-border/50 bg-card/50 backdrop-blur">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Violations by Category
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={typeData} layout="vertical" margin={{ left: 0, right: 20 }}>
              <XAxis type="number" tick={{ fontSize: 11, fill: "#71717a" }} />
              <YAxis
                type="category"
                dataKey="fullName"
                width={160}
                tick={{ fontSize: 10, fill: "#a1a1aa" }}
              />
              <Tooltip
                contentStyle={{
                  background: "hsl(var(--card))",
                  border: "1px solid hsl(var(--border))",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
                labelStyle={{ color: "hsl(var(--foreground))" }}
              />
              <Bar
                dataKey="count"
                radius={[0, 4, 4, 0]}
                fill="hsl(var(--primary))"
                maxBarSize={28}
              />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      <Card className="lg:col-span-2 border-border/50 bg-card/50 backdrop-blur">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Severity Distribution
          </CardTitle>
        </CardHeader>
        <CardContent className="flex items-center justify-center">
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={sevData}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={100}
                paddingAngle={3}
                dataKey="value"
              >
                {sevData.map((entry) => (
                  <Cell
                    key={entry.name}
                    fill={SEVERITY_COLORS[entry.name] || "#666"}
                    stroke="transparent"
                  />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  background: "hsl(var(--card))",
                  border: "1px solid hsl(var(--border))",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              />
            </PieChart>
          </ResponsiveContainer>
          <div className="space-y-2 pr-4">
            {sevData.map((s) => (
              <div key={s.name} className="flex items-center gap-2">
                <div
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ background: SEVERITY_COLORS[s.name] || "#666" }}
                />
                <span className="text-xs text-muted-foreground capitalize">{s.name}</span>
                <span className="text-xs font-semibold text-foreground ml-auto">{s.value}</span>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
