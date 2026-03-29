"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Bot, UserCheck, ChevronDown, FileCode2, AlertCircle, Copy, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { RemediationScript } from "@/types";
import { cn } from "@/lib/utils";

interface Props {
  scripts: RemediationScript[];
}

export function RemediationPanel({ scripts }: Props) {
  const autoScripts = scripts.filter((s) => s.type === "script");
  const decisions = scripts.filter((s) => s.type === "decision_package");

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardHeader className="pb-3">
        <CardTitle className="text-sm font-medium text-muted-foreground">
          Remediation Actions ({scripts.length})
        </CardTitle>
      </CardHeader>
      <CardContent>
        <Tabs defaultValue="auto" className="w-full">
          <TabsList className="w-full justify-start bg-muted/50 mb-4">
            <TabsTrigger value="auto" className="text-xs gap-1.5">
              <Bot className="h-3.5 w-3.5" />
              Automated Scripts ({autoScripts.length})
            </TabsTrigger>
            <TabsTrigger value="decisions" className="text-xs gap-1.5">
              <UserCheck className="h-3.5 w-3.5" />
              Decision Packages ({decisions.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="auto" className="space-y-2">
            {autoScripts.map((s, i) => (
              <ScriptItem key={i} script={s} />
            ))}
          </TabsContent>

          <TabsContent value="decisions" className="space-y-2">
            {decisions.map((s, i) => (
              <DecisionItem key={i} script={s} />
            ))}
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}

function ScriptItem({ script }: { script: RemediationScript }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const langIcon: Record<string, string> = { sql: "SQL", python: "PY", text: "TXT" };

  function handleCopy() {
    navigator.clipboard.writeText(script.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger asChild>
        <button className="w-full flex items-center gap-3 rounded-lg border border-transparent hover:border-border hover:bg-accent/50 px-4 py-3 text-left transition-all">
          <div className="flex h-7 w-7 items-center justify-center rounded bg-primary/10 text-[10px] font-bold text-primary">
            {langIcon[script.language || "text"] || "FIX"}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-foreground truncate">{script.filename || script.description}</p>
            <p className="text-[10px] text-muted-foreground truncate">{script.description}</p>
          </div>
          <Badge variant="outline" className={cn("text-[10px] shrink-0",
            script.severity === "critical" ? "bg-red-500/10 text-red-400 border-red-500/20" :
            script.severity === "high" ? "bg-amber-500/10 text-amber-400 border-amber-500/20" :
            "bg-yellow-500/10 text-yellow-400 border-yellow-500/20"
          )}>
            {script.violation_id}
          </Badge>
          <ChevronDown className={cn("h-3.5 w-3.5 text-muted-foreground transition-transform shrink-0", open && "rotate-180")} />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="mx-4 mb-3 rounded-lg border border-border bg-background overflow-hidden">
          <div className="flex items-center justify-between border-b border-border px-3 py-1.5 bg-muted/30">
            <div className="flex items-center gap-2">
              <FileCode2 className="h-3 w-3 text-muted-foreground" />
              <span className="text-[10px] font-mono text-muted-foreground">{script.filename}</span>
            </div>
            <div className="flex items-center gap-2">
              {script.requires_review && (
                <Badge variant="outline" className="text-[9px] bg-amber-500/10 text-amber-400 border-amber-500/20">
                  Review Required
                </Badge>
              )}
              <Button variant="ghost" size="sm" className="h-6 w-6 p-0" onClick={handleCopy}>
                {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
              </Button>
            </div>
          </div>
          <pre className="p-3 text-[11px] font-mono text-muted-foreground overflow-x-auto max-h-80 leading-relaxed">
            {script.content}
          </pre>
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

function DecisionItem({ script }: { script: RemediationScript }) {
  const [open, setOpen] = useState(false);

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger asChild>
        <button className="w-full flex items-center gap-3 rounded-lg border border-red-500/20 bg-red-500/5 hover:bg-red-500/10 px-4 py-3 text-left transition-all">
          <AlertCircle className="h-4 w-4 text-red-400 shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-foreground">{script.violation_id} — {script.description}</p>
            <p className="text-[10px] text-red-400">Urgency: {script.urgency || "HIGH"}</p>
          </div>
          <ChevronDown className={cn("h-3.5 w-3.5 text-muted-foreground transition-transform", open && "rotate-180")} />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <pre className="mx-4 mb-3 p-4 rounded-lg border border-border bg-background text-[11px] font-mono text-muted-foreground whitespace-pre-wrap max-h-96 overflow-y-auto leading-relaxed">
          {script.content}
        </pre>
      </CollapsibleContent>
    </Collapsible>
  );
}
