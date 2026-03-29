"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  ChevronDown,
  MapPin,
  Scale,
  ShieldAlert,
  Gauge,
  Wrench,
} from "lucide-react";
import type { Violation } from "@/types";
import { cn } from "@/lib/utils";

const sevBadge: Record<string, { class: string; label: string }> = {
  critical: { class: "bg-red-500/15 text-red-400 border-red-500/20", label: "Critical" },
  high: { class: "bg-amber-500/15 text-amber-400 border-amber-500/20", label: "High" },
  medium: { class: "bg-yellow-500/15 text-yellow-400 border-yellow-500/20", label: "Medium" },
  low: { class: "bg-emerald-500/15 text-emerald-400 border-emerald-500/20", label: "Low" },
  info: { class: "bg-blue-500/15 text-blue-400 border-blue-500/20", label: "Info" },
};

const statusBadge: Record<string, { class: string; label: string }> = {
  pending: { class: "bg-amber-500/10 text-amber-400 border-amber-500/20", label: "Pending" },
  in_progress: { class: "bg-blue-500/10 text-blue-400 border-blue-500/20", label: "In Progress" },
  completed: { class: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20", label: "Completed" },
  escalated: { class: "bg-red-500/10 text-red-400 border-red-500/20", label: "Escalated" },
  requires_human: { class: "bg-violet-500/10 text-violet-400 border-violet-500/20", label: "Human Review" },
};

interface Props {
  violations: Violation[];
}

export function ViolationsTable({ violations }: Props) {
  const [filterSev, setFilterSev] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<string | null>(null);

  const sevOptions = [...new Set(violations.map((v) => v.severity))];
  const typeOptions = [...new Set(violations.map((v) => v.violation_type))];

  let filtered = violations;
  if (filterSev) filtered = filtered.filter((v) => v.severity === filterSev);
  if (filterType) filtered = filtered.filter((v) => v.violation_type === filterType);

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardHeader className="pb-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            Detected Violations ({filtered.length})
          </CardTitle>
          <div className="flex flex-wrap gap-1.5">
            <Button
              variant={!filterSev ? "secondary" : "ghost"}
              size="sm"
              className="h-7 text-xs"
              onClick={() => setFilterSev(null)}
            >
              All
            </Button>
            {sevOptions.map((s) => (
              <Button
                key={s}
                variant={filterSev === s ? "secondary" : "ghost"}
                size="sm"
                className="h-7 text-xs capitalize"
                onClick={() => setFilterSev(filterSev === s ? null : s)}
              >
                {s}
              </Button>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5 mt-1">
          {typeOptions.map((t) => (
            <Button
              key={t}
              variant={filterType === t ? "secondary" : "ghost"}
              size="sm"
              className="h-6 text-[10px] px-2"
              onClick={() => setFilterType(filterType === t ? null : t)}
            >
              {t}
            </Button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="space-y-2">
        {filtered.map((v) => (
          <ViolationRow key={v.id} violation={v} />
        ))}
      </CardContent>
    </Card>
  );
}

function ViolationRow({ violation: v }: { violation: Violation }) {
  const [open, setOpen] = useState(false);
  const sev = sevBadge[v.severity] || sevBadge.info;
  const status = statusBadge[v.remediation_status] || statusBadge.pending;

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger asChild>
        <button
          className={cn(
            "w-full flex items-center gap-3 rounded-lg border px-4 py-3 text-left transition-all hover:bg-accent/50",
            open ? "bg-accent/30 border-border" : "border-transparent"
          )}
        >
          <div
            className={cn(
              "h-2 w-2 rounded-full shrink-0",
              v.severity === "critical" ? "bg-red-500" :
              v.severity === "high" ? "bg-amber-500" :
              v.severity === "medium" ? "bg-yellow-500" : "bg-emerald-500"
            )}
          />
          <span className="text-xs font-mono text-muted-foreground w-20 shrink-0">{v.id}</span>
          <span className="text-xs font-medium text-foreground flex-1 truncate">{v.violation_type}</span>
          <span className="hidden sm:block text-[10px] text-muted-foreground truncate max-w-48">{v.location}</span>
          <Badge variant="outline" className={cn("text-[10px] shrink-0", sev.class)}>{sev.label}</Badge>
          <span className="text-xs font-semibold text-foreground w-10 text-right">{v.risk_score.toFixed(1)}</span>
          <Badge
            variant="outline"
            className={cn(
              "text-[9px] shrink-0 px-1.5",
              v.confidence >= 0.85
                ? "bg-emerald-500/15 text-emerald-400 border-emerald-500/20"
                : v.confidence >= 0.70
                ? "bg-yellow-500/15 text-yellow-400 border-yellow-500/20"
                : "bg-red-500/15 text-red-400 border-red-500/20"
            )}
          >
            {v.confidence >= 0.85 ? "High" : v.confidence >= 0.70 ? "Med" : "Low"}
          </Badge>
          <ChevronDown className={cn("h-3.5 w-3.5 text-muted-foreground transition-transform shrink-0", open && "rotate-180")} />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="ml-5 border-l border-border pl-6 py-3 space-y-3">
          <p className="text-xs text-muted-foreground leading-relaxed">{v.description}</p>

          <div className="flex flex-wrap gap-4 text-[11px]">
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <MapPin className="h-3 w-3" /> <code className="text-foreground">{v.location}</code>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <Scale className="h-3 w-3" /> {v.regulatory_reference}
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <ShieldAlert className="h-3 w-3" /> Detected by: <span className="text-foreground font-medium">{v.detected_by}</span>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground">
              <Gauge className="h-3 w-3" /> Risk: <span className="text-foreground font-semibold">{v.risk_score.toFixed(1)}/10</span>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <Badge variant="outline" className={cn("text-[10px]", status.class)}>{status.label}</Badge>
            {v.pii_findings_count > 0 && (
              <Badge variant="outline" className="text-[10px] bg-red-500/10 text-red-400 border-red-500/20">
                {v.pii_findings_count} PII found
              </Badge>
            )}
            <Badge
              variant="outline"
              className={cn(
                "text-[10px]",
                v.confidence >= 0.85
                  ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  : v.confidence >= 0.70
                  ? "bg-yellow-500/10 text-yellow-400 border-yellow-500/20"
                  : "bg-red-500/10 text-red-400 border-red-500/20"
              )}
            >
              Confidence: {(v.confidence * 100).toFixed(0)}%
            </Badge>
            {v.needs_verification && (
              <Badge variant="outline" className="text-[10px] bg-amber-500/10 text-amber-400 border-amber-500/20">
                Needs Verification
              </Badge>
            )}
            {v.escalation_target && v.escalation_target.length > 0 && (
              <Badge variant="outline" className="text-[10px] bg-red-500/10 text-red-400 border-red-500/20">
                Escalated to {v.escalation_target}
              </Badge>
            )}
          </div>

          {v.remediation_action && (
            <div className="rounded-lg bg-background border border-border p-3">
              <div className="flex items-center gap-1.5 mb-2">
                <Wrench className="h-3 w-3 text-primary" />
                <span className="text-[10px] font-semibold uppercase tracking-wider text-primary">Remediation Plan</span>
              </div>
              <pre className="text-[11px] text-muted-foreground whitespace-pre-wrap font-mono leading-relaxed">
                {v.remediation_action}
              </pre>
            </div>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}
