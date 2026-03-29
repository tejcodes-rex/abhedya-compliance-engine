"use client";

import {
  Shield,
  Search,
  Eye,
  Brain,
  Sword,
  BookOpen,
  Landmark,
  BarChart3,
  Lock,
  Activity,
} from "lucide-react";
import { cn } from "@/lib/utils";

const agents = [
  { icon: Search, name: "Scout", role: "Legal Intelligence", key: "scout" },
  { icon: Eye, name: "Wraith", role: "Adversarial Auditor", key: "wraith" },
  { icon: Brain, name: "Strategist", role: "Reasoning Engine", key: "strategist" },
  { icon: Sword, name: "Sentinel", role: "Remediation Agent", key: "sentinel" },
];

const regulations = [
  { icon: BookOpen, name: "DPDP Act 2023" },
  { icon: Landmark, name: "RBI IT Governance" },
  { icon: BarChart3, name: "SEBI Compliance" },
  { icon: Lock, name: "SOC2 / ISO 27001" },
];

interface SidebarProps {
  activePhase: string;
  scanComplete: boolean;
}

export function Sidebar({ activePhase, scanComplete }: SidebarProps) {
  return (
    <aside className="hidden lg:flex w-64 flex-col border-r border-border bg-sidebar">
      {/* Logo */}
      <div className="flex items-center gap-3 px-6 py-5 border-b border-border">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 ring-1 ring-primary/25">
          <Shield className="h-5 w-5 text-primary" />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-tight text-foreground">ABHEDYA</h1>
          <p className="text-[10px] text-muted-foreground leading-tight">Compliance Shield</p>
        </div>
      </div>

      {/* Agent Council */}
      <div className="px-4 py-4">
        <p className="mb-3 px-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Agent Council
        </p>
        <div className="space-y-1">
          {agents.map((agent) => {
            const isActive = activePhase === agent.key;
            const isComplete = scanComplete || (
              agents.findIndex(a => a.key === activePhase) > agents.findIndex(a => a.key === agent.key)
            );

            return (
              <div
                key={agent.key}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 transition-all duration-200",
                  isActive && "bg-primary/10 ring-1 ring-primary/20",
                  !isActive && "hover:bg-accent"
                )}
              >
                <div className={cn(
                  "flex h-7 w-7 items-center justify-center rounded-md transition-colors",
                  isActive ? "bg-primary text-primary-foreground" :
                  isComplete ? "bg-emerald-500/10 text-emerald-500" :
                  "bg-muted text-muted-foreground"
                )}>
                  <agent.icon className="h-3.5 w-3.5" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-foreground truncate">{agent.name}</p>
                  <p className="text-[10px] text-muted-foreground truncate">{agent.role}</p>
                </div>
                {isActive && (
                  <Activity className="h-3 w-3 text-primary animate-pulse" />
                )}
                {isComplete && !isActive && (
                  <div className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Regulatory Coverage */}
      <div className="px-4 py-4 border-t border-border">
        <p className="mb-3 px-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Regulatory Coverage
        </p>
        <div className="space-y-1">
          {regulations.map((reg) => (
            <div key={reg.name} className="flex items-center gap-2.5 px-3 py-1.5">
              <reg.icon className="h-3.5 w-3.5 text-muted-foreground" />
              <span className="text-xs text-muted-foreground">{reg.name}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Footer */}
      <div className="mt-auto border-t border-border px-6 py-4">
        <p className="text-[10px] text-muted-foreground">Team Abhedya</p>
        <p className="text-[10px] text-muted-foreground">ET Gen AI Hackathon 2026</p>
      </div>
    </aside>
  );
}
