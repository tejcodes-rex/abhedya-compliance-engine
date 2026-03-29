"use client";

import { Card, CardContent } from "@/components/ui/card";
import {
  TrendingDown,
  Clock,
  IndianRupee,
  ShieldCheck,
} from "lucide-react";
import type { RiskSummary } from "@/types";
import { cn } from "@/lib/utils";

interface ImpactMetricsProps {
  summary: RiskSummary;
}

export function ImpactMetrics({ summary }: ImpactMetricsProps) {
  const metrics = [
    {
      label: "Penalty Exposure",
      before: `${summary.max_single_penalty_crore || 0}`,
      beforeUnit: "Cr max",
      after: `${summary.cumulative_penalty_exposure_crore || 0} Cr cumulative`,
      icon: TrendingDown,
      color: "text-red-500",
      bg: "bg-red-500/10",
      description: "Max single penalty (penalties may not be additive)",
    },
    {
      label: "Time Savings",
      before: `${summary.manual_audit_hours || 0}h`,
      beforeUnit: "manual",
      after: summary.time_comparison || `${summary.automated_scan_minutes || 0} min`,
      icon: Clock,
      color: "text-cyan-500",
      bg: "bg-cyan-500/10",
      description: summary.time_comparison || `Manual: ${summary.manual_audit_hours || 0}+ hours, Automated: ${summary.automated_scan_minutes || 0} min`,
    },
    {
      label: "Annual Savings",
      before: `${summary.annual_savings_lakhs || 0}`,
      beforeUnit: "L/yr",
      after: "saved",
      icon: IndianRupee,
      color: "text-emerald-500",
      bg: "bg-emerald-500/10",
      description: "Estimated savings from automated quarterly audits",
    },
    {
      label: "Risk Reduction",
      before: `${summary.risk_reduction_percent || 0}%`,
      beforeUnit: "",
      after: "auto-fixable",
      icon: ShieldCheck,
      color: "text-violet-500",
      bg: "bg-violet-500/10",
      description: `${summary.auto_fixable} automated + ${summary.requires_human} requiring review`,
    },
  ];

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardContent className="p-4">
        <p className="text-sm font-medium text-muted-foreground mb-3">
          Impact Quantification
        </p>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {metrics.map((m) => (
            <div
              key={m.label}
              className="rounded-lg border border-border bg-background p-3"
            >
              <div className="flex items-center gap-2 mb-2">
                <div
                  className={cn(
                    "flex h-7 w-7 items-center justify-center rounded-md",
                    m.bg
                  )}
                >
                  <m.icon className={cn("h-3.5 w-3.5", m.color)} />
                </div>
                <span className="text-[11px] font-medium text-muted-foreground">
                  {m.label}
                </span>
              </div>
              <div className="space-y-1">
                <div className="flex items-baseline gap-1">
                  <span className={cn("text-xl font-bold tracking-tight", m.color)}>
                    {m.before}
                  </span>
                  {m.beforeUnit && (
                    <span className="text-xs text-muted-foreground">
                      {m.beforeUnit}
                    </span>
                  )}
                </div>
                <p className="text-[10px] text-muted-foreground leading-relaxed">
                  {m.description}
                </p>
              </div>
            </div>
          ))}
        </div>
        {/* Confidence indicator */}
        {summary.analysis_confidence > 0 && (
          <div className="mt-3 flex items-center gap-2 text-[11px] text-muted-foreground">
            <div
              className={cn(
                "h-1.5 w-1.5 rounded-full",
                summary.analysis_confidence >= 0.8
                  ? "bg-emerald-500"
                  : summary.analysis_confidence >= 0.6
                  ? "bg-amber-500"
                  : "bg-red-500"
              )}
            />
            Analysis confidence: {(summary.analysis_confidence * 100).toFixed(0)}%
            {summary.analysis_confidence >= 0.8
              ? " (LLM-enhanced)"
              : " (rule-based)"}
            {summary.escalated_count > 0 &&
              ` | ${summary.escalated_count} escalated`}
            {summary.needs_verification_count > 0 &&
              ` | ${summary.needs_verification_count} need verification`}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
