"use client";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Search, Eye, Brain, Sword, CheckCircle2, Clock, RotateCcw, AlertTriangle, Sparkles } from "lucide-react";
import type { AgentDeliberation, PhaseLogEntry } from "@/types";
import { cn } from "@/lib/utils";

const phaseConfig: Record<string, { icon: typeof Search; color: string; bg: string }> = {
  scout: { icon: Search, color: "text-cyan-400", bg: "bg-cyan-400/10" },
  wraith: { icon: Eye, color: "text-violet-400", bg: "bg-violet-400/10" },
  strategist: { icon: Brain, color: "text-amber-400", bg: "bg-amber-400/10" },
  sentinel: { icon: Sword, color: "text-emerald-400", bg: "bg-emerald-400/10" },
  complete: { icon: CheckCircle2, color: "text-emerald-400", bg: "bg-emerald-400/10" },
  feedback_scout: { icon: RotateCcw, color: "text-orange-400", bg: "bg-orange-400/10" },
};

interface Props {
  deliberations: AgentDeliberation[];
  phaseLog: PhaseLogEntry[];
}

export function AgentLog({ deliberations, phaseLog }: Props) {
  return (
    <div className="space-y-4">
      {/* Execution Timeline */}
      <Card className="border-border/50 bg-card/50 backdrop-blur">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
            <Clock className="h-4 w-4" />
            Execution Timeline
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="relative space-y-0">
            {phaseLog.map((entry, i) => {
              const config = phaseConfig[entry.phase] || phaseConfig.complete;
              const Icon = config.icon;
              const isLast = i === phaseLog.length - 1;

              return (
                <div key={i} className="flex gap-3">
                  {/* Timeline line */}
                  <div className="flex flex-col items-center">
                    <div className={cn("flex h-7 w-7 items-center justify-center rounded-full shrink-0", config.bg)}>
                      <Icon className={cn("h-3.5 w-3.5", config.color)} />
                    </div>
                    {!isLast && <div className="w-px flex-1 bg-border my-1" />}
                  </div>

                  {/* Content */}
                  <div className={cn("pb-4 min-w-0", isLast && "pb-0")}>
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className={cn("text-xs font-semibold uppercase", config.color)}>
                        {entry.phase}
                      </span>
                      <span className="text-[10px] text-muted-foreground">
                        {new Date(entry.timestamp).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground leading-relaxed">{entry.message}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Agent Deliberation */}
      <Card className="border-border/50 bg-card/50 backdrop-blur">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
            <Brain className="h-4 w-4" />
            Agent Deliberation Log
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {deliberations.map((d, i) => {
            const config = phaseConfig[d.sender.toLowerCase()] || phaseConfig.strategist;
            const Icon = config.icon;

            const isEscalation =
              d.metadata?.escalation === true ||
              /ESCALATION|REQUIRES_HUMAN/i.test(d.content);

            const isLLM =
              d.metadata?.llm_used === true ||
              /LLM-ENHANCED|LLM-DETECTED|LLM conflict/i.test(d.content);

            return (
              <div
                key={i}
                className={cn(
                  "flex gap-3 items-start rounded-lg px-2 py-1.5",
                  isEscalation && "bg-red-500/10 border border-red-500/20",
                  !isEscalation && isLLM && "bg-violet-500/8 border border-violet-500/15"
                )}
              >
                <div className={cn("flex h-6 w-6 items-center justify-center rounded-md shrink-0 mt-0.5", config.bg)}>
                  <Icon className={cn("h-3 w-3", config.color)} />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span className={cn("text-[10px] font-semibold uppercase", config.color)}>{d.sender}</span>
                    {isEscalation && (
                      <span className="inline-flex items-center gap-0.5 rounded bg-red-500/20 px-1.5 py-0.5 text-[9px] font-bold uppercase text-red-400">
                        <AlertTriangle className="h-2.5 w-2.5" />
                        Escalation
                      </span>
                    )}
                    {isLLM && (
                      <span className="inline-flex items-center gap-0.5 rounded bg-violet-500/20 px-1.5 py-0.5 text-[9px] font-bold uppercase text-violet-400">
                        <Sparkles className="h-2.5 w-2.5" />
                        AI
                      </span>
                    )}
                  </div>
                  <p className={cn(
                    "text-xs text-muted-foreground leading-relaxed whitespace-pre-wrap mt-0.5",
                    isEscalation && "font-semibold text-red-300"
                  )}>
                    {d.content}
                  </p>
                </div>
              </div>
            );
          })}
        </CardContent>
      </Card>
    </div>
  );
}
