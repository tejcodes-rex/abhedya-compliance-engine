"use client";

import { useState, useCallback } from "react";
import { Sidebar } from "@/components/dashboard/Sidebar";
import { MetricCards } from "@/components/dashboard/MetricCards";
import { ViolationsChart } from "@/components/dashboard/ViolationsChart";
import { ViolationsTable } from "@/components/dashboard/ViolationsTable";
import { RemediationPanel } from "@/components/dashboard/RemediationPanel";
import { AgentLog } from "@/components/dashboard/AgentLog";
import { PIIScanner } from "@/components/dashboard/PIIScanner";
import { RegulatorySearch } from "@/components/dashboard/RegulatorySearch";
import { ImpactMetrics } from "@/components/dashboard/ImpactMetrics";
import { AuditTrail } from "@/components/dashboard/AuditTrail";
import { InfraUpload } from "@/components/dashboard/InfraUpload";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import {
  Shield,
  Play,
  Loader2,
  LayoutDashboard,
  AlertTriangle,
  Wrench,
  Brain,
  Fingerprint,
  BookOpen,
  Menu,
  Search,
  Eye,
  Sword,
  Zap,
  Lock,
  Server,
  Download,
  ShieldCheck,
} from "lucide-react";
import { runScan } from "@/lib/api";
import type { ScanReport } from "@/types";
import { cn } from "@/lib/utils";

const PHASES = [
  { key: "scout", label: "Scout", icon: Search, desc: "Analyzing regulatory landscape..." },
  { key: "wraith", label: "Wraith", icon: Eye, desc: "Scanning infrastructure for violations..." },
  { key: "strategist", label: "Strategist", icon: Brain, desc: "Computing risk scores..." },
  { key: "sentinel", label: "Sentinel", icon: Sword, desc: "Generating remediation scripts..." },
];

export default function Home() {
  const [report, setReport] = useState<ScanReport | null>(null);
  const [scanning, setScanning] = useState(false);
  const [activePhase, setActivePhase] = useState("idle");
  const [progress, setProgress] = useState(0);
  const [scanComplete, setScanComplete] = useState(false);
  const [scanError, setScanError] = useState("");

  const executeScan = useCallback(async (infraData?: object) => {
    setScanning(true);
    setScanComplete(false);
    setReport(null);
    setScanError("");

    // Animate phases
    for (let i = 0; i < PHASES.length; i++) {
      setActivePhase(PHASES[i].key);
      setProgress(((i + 1) / PHASES.length) * 80);
      await new Promise((r) => setTimeout(r, 600));
    }

    try {
      const data = await runScan(infraData);
      setReport(data);
      setProgress(100);
      setActivePhase("complete");
      setScanComplete(true);
    } catch {
      setScanError("Scan failed. Make sure the backend API is running on port 8000.");
      setActivePhase("idle");
      setProgress(0);
    } finally {
      setScanning(false);
    }
  }, []);

  const handleScan = useCallback(() => executeScan(), [executeScan]);

  const handleCustomScan = useCallback(
    (infraData: object) => executeScan(infraData),
    [executeScan]
  );

  const handleExportReport = useCallback(() => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `abhedya-compliance-report-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }, [report]);

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Desktop Sidebar */}
      <Sidebar activePhase={activePhase} scanComplete={scanComplete} />

      {/* Main Content */}
      <main className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Bar */}
        <header className="flex items-center justify-between border-b border-border px-4 py-3 lg:px-6 shrink-0">
          <div className="flex items-center gap-3">
            {/* Mobile menu */}
            <Sheet>
              <SheetTrigger asChild>
                <Button variant="ghost" size="sm" className="lg:hidden h-8 w-8 p-0">
                  <Menu className="h-4 w-4" />
                </Button>
              </SheetTrigger>
              <SheetContent side="left" className="w-64 p-0">
                <Sidebar activePhase={activePhase} scanComplete={scanComplete} />
              </SheetContent>
            </Sheet>

            <div className="flex items-center gap-2 lg:hidden">
              <Shield className="h-5 w-5 text-primary" />
              <span className="text-sm font-semibold">ABHEDYA</span>
            </div>

            <div className="hidden lg:block">
              <h2 className="text-sm font-semibold text-foreground">Compliance Dashboard</h2>
              <p className="text-[11px] text-muted-foreground">
                Sovereign Multi-Agent Compliance Monitoring
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Compliance Score Indicator */}
            {report && (
              <div className="hidden sm:flex items-center gap-2 rounded-lg border border-border px-3 py-1.5">
                <div className={cn(
                  "h-2 w-2 rounded-full",
                  report.compliance_score > 70 ? "bg-emerald-500" :
                  report.compliance_score > 40 ? "bg-amber-500" : "bg-red-500"
                )} />
                <span className="text-xs font-semibold">{report.compliance_score.toFixed(0)}</span>
                <span className="text-[10px] text-muted-foreground">/100</span>
              </div>
            )}

            {/* Export Report */}
            {report && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleExportReport}
                className="gap-1.5 hidden sm:flex"
              >
                <Download className="h-3.5 w-3.5" />
                <span className="text-xs">Export</span>
              </Button>
            )}

            <Button
              onClick={handleScan}
              disabled={scanning}
              size="sm"
              className="gap-2"
            >
              {scanning ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              <span className="hidden sm:inline">{scanning ? "Scanning..." : "Launch Scan"}</span>
              <span className="sm:hidden">{scanning ? "..." : "Scan"}</span>
            </Button>
          </div>
        </header>

        {/* Scan Progress */}
        {scanning && (
          <div className="border-b border-border px-4 py-3 lg:px-6 bg-card/50 shrink-0">
            <div className="flex items-center gap-4 mb-2">
              {PHASES.map((p) => {
                const Icon = p.icon;
                const isActive = activePhase === p.key;
                const isDone = PHASES.findIndex((x) => x.key === activePhase) > PHASES.findIndex((x) => x.key === p.key);

                return (
                  <div key={p.key} className="flex items-center gap-2">
                    <div className={cn(
                      "flex h-6 w-6 items-center justify-center rounded-md transition-all",
                      isActive ? "bg-primary text-primary-foreground" :
                      isDone ? "bg-emerald-500/10 text-emerald-500" :
                      "bg-muted text-muted-foreground"
                    )}>
                      <Icon className="h-3 w-3" />
                    </div>
                    <span className={cn(
                      "text-xs hidden sm:inline transition-colors",
                      isActive ? "text-primary font-medium" :
                      isDone ? "text-emerald-500" : "text-muted-foreground"
                    )}>
                      {p.label}
                    </span>
                  </div>
                );
              })}
            </div>
            <Progress value={progress} className="h-1" />
            <p className="text-[11px] text-muted-foreground mt-1.5">
              {PHASES.find((p) => p.key === activePhase)?.desc || "Initializing..."}
            </p>
          </div>
        )}

        {/* Error state */}
        {scanError && (
          <div className="border-b border-red-500/20 bg-red-500/5 px-4 py-3 lg:px-6 shrink-0">
            <p className="text-xs text-red-400">{scanError}</p>
          </div>
        )}

        {/* Content Area */}
        <div className="flex-1 overflow-y-auto">
          {report ? (
            <div className="p-4 lg:p-6 space-y-4">
              <MetricCards summary={report.risk_summary} score={report.compliance_score} />

              <Tabs defaultValue="overview" className="w-full">
                <TabsList className="w-full justify-start bg-muted/50 overflow-x-auto flex-nowrap">
                  <TabsTrigger value="overview" className="text-xs gap-1.5 shrink-0">
                    <LayoutDashboard className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Overview</span>
                  </TabsTrigger>
                  <TabsTrigger value="violations" className="text-xs gap-1.5 shrink-0">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Violations</span>
                  </TabsTrigger>
                  <TabsTrigger value="remediation" className="text-xs gap-1.5 shrink-0">
                    <Wrench className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Remediation</span>
                  </TabsTrigger>
                  <TabsTrigger value="agents" className="text-xs gap-1.5 shrink-0">
                    <Brain className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Agent Log</span>
                  </TabsTrigger>
                  <TabsTrigger value="audit" className="text-xs gap-1.5 shrink-0">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Audit Trail</span>
                  </TabsTrigger>
                  <TabsTrigger value="pii" className="text-xs gap-1.5 shrink-0">
                    <Fingerprint className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">PII Scanner</span>
                  </TabsTrigger>
                  <TabsTrigger value="regulatory" className="text-xs gap-1.5 shrink-0">
                    <BookOpen className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Regulations</span>
                  </TabsTrigger>
                </TabsList>

                <TabsContent value="overview" className="mt-4 space-y-4">
                  <ImpactMetrics summary={report.risk_summary} />
                  <ViolationsChart violations={report.violations} />
                  {/* Recommendations */}
                  <Card className="border-border/50 bg-card/50 backdrop-blur">
                    <CardContent className="p-4">
                      <p className="text-sm font-medium text-muted-foreground mb-3">Priority Recommendations</p>
                      <div className="space-y-2">
                        {report.recommendations.map((rec, i) => (
                          <div key={i} className="flex gap-3 rounded-lg border border-border bg-background px-4 py-2.5">
                            <span className="text-xs font-mono text-muted-foreground shrink-0 mt-0.5">{String(i + 1).padStart(2, "0")}</span>
                            <p className="text-xs text-muted-foreground leading-relaxed">{rec}</p>
                          </div>
                        ))}
                      </div>
                    </CardContent>
                  </Card>
                </TabsContent>

                <TabsContent value="violations" className="mt-4">
                  <ViolationsTable violations={report.violations} />
                </TabsContent>

                <TabsContent value="remediation" className="mt-4">
                  <RemediationPanel scripts={report.remediation_scripts} />
                </TabsContent>

                <TabsContent value="agents" className="mt-4">
                  <AgentLog
                    deliberations={report.agent_deliberations}
                    phaseLog={report.phase_log}
                  />
                </TabsContent>

                <TabsContent value="audit" className="mt-4">
                  <AuditTrail />
                </TabsContent>

                <TabsContent value="pii" className="mt-4">
                  <PIIScanner />
                </TabsContent>

                <TabsContent value="regulatory" className="mt-4">
                  <RegulatorySearch />
                </TabsContent>
              </Tabs>
            </div>
          ) : (
            /* Landing Page */
            <div className="p-4 lg:p-6">
              {/* Hero Section */}
              <div className="text-center py-12 lg:py-20 max-w-3xl mx-auto">
                <div className="flex justify-center mb-6">
                  <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-primary/10 ring-1 ring-primary/25">
                    <Shield className="h-8 w-8 text-primary" />
                  </div>
                </div>
                <h1 className="text-3xl lg:text-4xl font-bold tracking-tight text-foreground mb-3">
                  ABHEDYA
                </h1>
                <p className="text-base text-muted-foreground mb-2">
                  Sovereign Multi-Agent Ecosystem for Autonomous Compliance
                </p>
                <p className="text-sm text-muted-foreground/70 max-w-xl mx-auto mb-8">
                  Four AI agents collaborate in real-time to detect regulatory violations, assess risk,
                  and auto-generate remediation — all within your security perimeter.
                </p>
                <Button onClick={handleScan} disabled={scanning} size="lg" className="gap-2">
                  {scanning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                  Launch Compliance Scan
                </Button>
              </div>

              {/* Agent Cards */}
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 mb-8">
                {[
                  { icon: Search, name: "Scout", role: "Legal Intelligence", desc: "RAG-powered regulatory knowledge base. Translates DPDP Act, RBI, SEBI requirements into technical controls.", color: "text-cyan-400", bg: "bg-cyan-400/10" },
                  { icon: Eye, name: "Wraith", role: "Adversarial Auditor", desc: "Continuous infrastructure scanning with NER-based PII detection. Finds dark PII, shadow AI leaks, encryption gaps.", color: "text-violet-400", bg: "bg-violet-400/10" },
                  { icon: Brain, name: "Strategist", role: "Reasoning Engine", desc: "Risk calculus with conflict resolution. Weighs competing constraints and generates prioritized remediation plans.", color: "text-amber-400", bg: "bg-amber-400/10" },
                  { icon: Sword, name: "Sentinel", role: "Remediation Agent", desc: "Auto-generates SQL and Python fix scripts. Creates executive decision packages for items requiring human judgment.", color: "text-emerald-400", bg: "bg-emerald-400/10" },
                ].map((agent) => (
                  <Card key={agent.name} className="border-border/50 bg-card/50 backdrop-blur hover:border-border transition-colors">
                    <CardContent className="p-5">
                      <div className={cn("flex h-9 w-9 items-center justify-center rounded-lg mb-3", agent.bg)}>
                        <agent.icon className={cn("h-4.5 w-4.5", agent.color)} />
                      </div>
                      <h3 className="text-sm font-semibold text-foreground mb-0.5">{agent.name}</h3>
                      <p className={cn("text-[11px] font-medium mb-2", agent.color)}>{agent.role}</p>
                      <p className="text-xs text-muted-foreground leading-relaxed">{agent.desc}</p>
                    </CardContent>
                  </Card>
                ))}
              </div>

              {/* Custom Infrastructure Upload */}
              <div className="mb-8">
                <InfraUpload onScanWithInfra={handleCustomScan} scanning={scanning} />
              </div>

              {/* Key Capabilities */}
              <div className="grid gap-4 sm:grid-cols-3 mb-8">
                {[
                  { icon: Lock, title: "Zero-Knowledge Auditing", desc: "Analyzes compliance without accessing protected data. Operates on metadata, schemas, and access patterns." },
                  { icon: Server, title: "Sovereign Local Inference", desc: "Deploys entirely within your security perimeter. No external API calls. Full data sovereignty." },
                  { icon: Zap, title: "Agentic Negotiation", desc: "Agents engage in genuine deliberation to resolve competing compliance vs. operational constraints." },
                ].map((cap) => (
                  <Card key={cap.title} className="border-border/50 bg-card/50 backdrop-blur">
                    <CardContent className="p-5">
                      <cap.icon className="h-5 w-5 text-primary mb-3" />
                      <h3 className="text-xs font-semibold text-foreground mb-1">{cap.title}</h3>
                      <p className="text-[11px] text-muted-foreground leading-relaxed">{cap.desc}</p>
                    </CardContent>
                  </Card>
                ))}
              </div>

              {/* Interactive Tools */}
              <div className="grid gap-4 lg:grid-cols-2">
                <PIIScanner />
                <RegulatorySearch />
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
