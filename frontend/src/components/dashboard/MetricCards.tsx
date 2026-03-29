"use client";

import { Card, CardContent } from "@/components/ui/card";
import {
  AlertTriangle,
  ShieldAlert,
  ShieldCheck,
  Bot,
  UserCheck,
} from "lucide-react";
import type { RiskSummary } from "@/types";
import { cn } from "@/lib/utils";

interface MetricCardsProps {
  summary: RiskSummary;
  score: number;
}

export function MetricCards({ summary, score }: MetricCardsProps) {
  const metrics = [
    {
      label: "Compliance Score",
      value: `${score.toFixed(0)}`,
      suffix: "/100",
      icon: ShieldCheck,
      color: score > 70 ? "text-emerald-500" : score > 40 ? "text-amber-500" : "text-red-500",
      bg: score > 70 ? "bg-emerald-500/10" : score > 40 ? "bg-amber-500/10" : "bg-red-500/10",
    },
    {
      label: "Total Violations",
      value: summary.total_violations.toString(),
      icon: AlertTriangle,
      color: "text-red-500",
      bg: "bg-red-500/10",
    },
    {
      label: "Critical",
      value: summary.critical.toString(),
      icon: ShieldAlert,
      color: "text-red-500",
      bg: "bg-red-500/10",
    },
    {
      label: "High Severity",
      value: summary.high.toString(),
      icon: AlertTriangle,
      color: "text-amber-500",
      bg: "bg-amber-500/10",
    },
    {
      label: "Auto-Fixable",
      value: summary.auto_fixable.toString(),
      icon: Bot,
      color: "text-emerald-500",
      bg: "bg-emerald-500/10",
    },
    {
      label: "Human Review",
      value: summary.requires_human.toString(),
      icon: UserCheck,
      color: "text-violet-500",
      bg: "bg-violet-500/10",
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      {metrics.map((m) => (
        <Card key={m.label} className="border-border/50 bg-card/50 backdrop-blur">
          <CardContent className="p-4">
            <div className="flex items-center justify-between mb-3">
              <div className={cn("flex h-8 w-8 items-center justify-center rounded-lg", m.bg)}>
                <m.icon className={cn("h-4 w-4", m.color)} />
              </div>
            </div>
            <div className="space-y-0.5">
              <p className={cn("text-2xl font-bold tracking-tight", m.color)}>
                {m.value}
                {m.suffix && <span className="text-sm font-normal text-muted-foreground">{m.suffix}</span>}
              </p>
              <p className="text-[11px] text-muted-foreground">{m.label}</p>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
