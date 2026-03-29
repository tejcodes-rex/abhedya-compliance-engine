"use client";

import { useState, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  ShieldCheck,
  ShieldAlert,
  RefreshCw,
  Link2,
  Hash,
  Clock,
  Loader2,
} from "lucide-react";
import { getAuditTrail } from "@/lib/api";
import { cn } from "@/lib/utils";

interface AuditEntry {
  id: string;
  correlation_id: string;
  timestamp: string;
  event_type: string;
  agent: string;
  action: string;
  details: Record<string, unknown>;
  previous_hash: string;
  hash: string;
}

interface AuditData {
  entries: AuditEntry[];
  integrity: { intact: boolean; entries_checked: number; errors: string[] };
  correlation_id: string;
  total_entries: number;
}

const agentColors: Record<string, string> = {
  Orchestrator: "text-blue-400",
  Scout: "text-cyan-400",
  Wraith: "text-violet-400",
  Strategist: "text-amber-400",
  Sentinel: "text-emerald-400",
  Escalation: "text-red-400",
  LangGraph: "text-purple-400",
};

export function AuditTrail() {
  const [audit, setAudit] = useState<AuditData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);

  const fetchAudit = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getAuditTrail();
      setAudit(data);
    } catch {
      setError("No audit trail available. Run a scan first.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAudit();
  }, []);

  return (
    <div className="space-y-4">
      {/* Integrity Status */}
      <Card className="border-border/50 bg-card/50 backdrop-blur">
        <CardContent className="p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              {audit?.integrity.intact ? (
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/10">
                  <ShieldCheck className="h-5 w-5 text-emerald-500" />
                </div>
              ) : (
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-red-500/10">
                  <ShieldAlert className="h-5 w-5 text-red-500" />
                </div>
              )}
              <div>
                <p className="text-sm font-semibold text-foreground">
                  {audit
                    ? audit.integrity.intact
                      ? "Chain Integrity Verified"
                      : "Integrity Violation Detected"
                    : "Audit Trail"}
                </p>
                <p className="text-[11px] text-muted-foreground">
                  {audit
                    ? `SHA-256 chain: ${audit.total_entries} entries verified | Correlation: ${audit.correlation_id.slice(0, 8)}...`
                    : "Load audit trail to verify chain integrity"}
                </p>
              </div>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={fetchAudit}
              disabled={loading}
              className="gap-1.5"
            >
              {loading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" />
              )}
              Verify
            </Button>
          </div>
          {audit?.integrity.errors && audit.integrity.errors.length > 0 && (
            <div className="mt-3 rounded-lg border border-red-500/30 bg-red-500/5 p-3">
              <p className="text-xs font-medium text-red-400 mb-1">Chain Errors:</p>
              {audit.integrity.errors.map((err, i) => (
                <p key={i} className="text-[11px] text-red-400/80">{err}</p>
              ))}
            </div>
          )}
          {error && (
            <p className="mt-3 text-xs text-muted-foreground">{error}</p>
          )}
        </CardContent>
      </Card>

      {/* Audit Entries */}
      {audit && audit.entries.length > 0 && (
        <Card className="border-border/50 bg-card/50 backdrop-blur">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
              <Link2 className="h-4 w-4" />
              Tamper-Evident Chain ({audit.total_entries} entries)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-0">
            {audit.entries.map((entry, i) => {
              const isExpanded = expanded === entry.id;
              return (
                <div
                  key={entry.id}
                  className="relative"
                >
                  {/* Chain connector */}
                  {i > 0 && (
                    <div className="absolute left-[13px] -top-3 h-3 w-px bg-border" />
                  )}

                  <button
                    onClick={() => setExpanded(isExpanded ? null : entry.id)}
                    className="w-full text-left flex gap-3 rounded-lg p-2 hover:bg-accent/50 transition-colors"
                  >
                    {/* Chain link icon */}
                    <div className="flex flex-col items-center shrink-0">
                      <div className="flex h-7 w-7 items-center justify-center rounded-full bg-muted">
                        <Hash className="h-3 w-3 text-muted-foreground" />
                      </div>
                    </div>

                    {/* Entry content */}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 mb-0.5">
                        <span className={cn(
                          "text-[10px] font-semibold uppercase",
                          agentColors[entry.agent] || "text-muted-foreground"
                        )}>
                          {entry.agent}
                        </span>
                        <span className="text-[10px] text-muted-foreground/50">
                          {entry.event_type}
                        </span>
                        <span className="text-[10px] text-muted-foreground/50 ml-auto flex items-center gap-1">
                          <Clock className="h-2.5 w-2.5" />
                          {new Date(entry.timestamp).toLocaleTimeString()}
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground truncate">
                        {entry.action}
                      </p>

                      {/* Expanded: show hash chain */}
                      {isExpanded && (
                        <div className="mt-2 rounded-md bg-muted/50 p-2 space-y-1.5">
                          <div>
                            <span className="text-[9px] uppercase text-muted-foreground/70">Entry ID</span>
                            <p className="text-[10px] font-mono text-muted-foreground break-all">{entry.id}</p>
                          </div>
                          <div>
                            <span className="text-[9px] uppercase text-muted-foreground/70">SHA-256 Hash</span>
                            <p className="text-[10px] font-mono text-emerald-400 break-all">{entry.hash}</p>
                          </div>
                          <div>
                            <span className="text-[9px] uppercase text-muted-foreground/70">Previous Hash</span>
                            <p className="text-[10px] font-mono text-amber-400 break-all">
                              {entry.previous_hash === "GENESIS" ? "GENESIS (first entry)" : entry.previous_hash}
                            </p>
                          </div>
                          {Object.keys(entry.details).length > 0 && (
                            <div>
                              <span className="text-[9px] uppercase text-muted-foreground/70">Details</span>
                              <pre className="text-[10px] font-mono text-muted-foreground mt-0.5 overflow-x-auto">
                                {JSON.stringify(entry.details, null, 2)}
                              </pre>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </button>
                </div>
              );
            })}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
