"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Fingerprint, ShieldAlert, ShieldCheck, Loader2 } from "lucide-react";
import { scanPII } from "@/lib/api";
import { cn } from "@/lib/utils";

const PII_COLORS: Record<string, string> = {
  Aadhaar: "bg-red-500/15 text-red-400 border-red-500/20",
  PAN: "bg-amber-500/15 text-amber-400 border-amber-500/20",
  Phone: "bg-blue-500/15 text-blue-400 border-blue-500/20",
  Email: "bg-violet-500/15 text-violet-400 border-violet-500/20",
  IFSC: "bg-cyan-500/15 text-cyan-400 border-cyan-500/20",
  "Credit Card": "bg-red-500/15 text-red-400 border-red-500/20",
  Passport: "bg-amber-500/15 text-amber-400 border-amber-500/20",
  GST: "bg-emerald-500/15 text-emerald-400 border-emerald-500/20",
};

const SAMPLE_TEXT =
  "Customer Rajesh Kumar (ID: 12345) called from +91-9876543210 regarding " +
  "loan application. Aadhaar: 1234 5678 9012, PAN: ABCDE1234F. " +
  "Email: rajesh.kumar@email.com. He mentioned his bank account " +
  "IFSC: SBIN0001234 and wants statement sent to his address in Mumbai.";

export function PIIScanner() {
  const [text, setText] = useState(SAMPLE_TEXT);
  const [findings, setFindings] = useState<any[]>([]);
  const [maskedText, setMaskedText] = useState("");
  const [loading, setLoading] = useState(false);
  const [scanned, setScanned] = useState(false);

  async function handleScan() {
    setLoading(true);
    try {
      const result = await scanPII(text);
      setFindings(result.findings || []);
      setMaskedText(result.masked_text || "");
      setScanned(true);
    } catch {
      // Fallback: do client-side regex scan
      const patterns: Record<string, RegExp> = {
        Aadhaar: /\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b/g,
        PAN: /\b[A-Z]{5}\d{4}[A-Z]\b/g,
        Phone: /\b(?:\+91[\s-]?)?[6-9]\d{9}\b/g,
        Email: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g,
        IFSC: /\b[A-Z]{4}0[A-Z0-9]{6}\b/g,
      };
      const found: any[] = [];
      let masked = text;
      for (const [type, regex] of Object.entries(patterns)) {
        const matches = text.matchAll(regex);
        for (const match of matches) {
          found.push({ pii_type: type, context: `Found near: ...${text.slice(Math.max(0, match.index! - 15), match.index! + match[0].length + 15)}...` });
        }
        masked = masked.replace(regex, `[${type.toUpperCase()}_REDACTED]`);
      }
      setFindings(found);
      setMaskedText(masked);
      setScanned(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardHeader className="pb-3">
        <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
          <Fingerprint className="h-4 w-4" />
          Live PII Scanner
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">
          Paste any text to detect PII patterns — Aadhaar, PAN, Phone, Email, IFSC, and more.
        </p>
        <Textarea
          value={text}
          onChange={(e) => { setText(e.target.value); setScanned(false); }}
          rows={5}
          className="font-mono text-xs bg-background resize-none"
          placeholder="Paste text here to scan for PII..."
        />
        <Button onClick={handleScan} disabled={loading || !text.trim()} size="sm" className="gap-2">
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Fingerprint className="h-3.5 w-3.5" />}
          Scan for PII
        </Button>

        {scanned && (
          <div className="space-y-3 pt-2">
            {findings.length > 0 ? (
              <>
                <div className="flex items-center gap-2 text-red-400">
                  <ShieldAlert className="h-4 w-4" />
                  <span className="text-sm font-semibold">{findings.length} PII instances detected</span>
                </div>
                <div className="space-y-1.5">
                  {findings.map((f, i) => (
                    <div key={i} className="flex items-start gap-2 rounded-lg border border-border bg-background px-3 py-2">
                      <Badge variant="outline" className={cn("text-[10px] shrink-0 mt-0.5", PII_COLORS[f.pii_type] || "")}>
                        {f.pii_type}
                      </Badge>
                      <span className="text-[11px] text-muted-foreground font-mono">{f.context}</span>
                    </div>
                  ))}
                </div>
                {maskedText && (
                  <div>
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-primary mb-1.5">Masked Output</p>
                    <pre className="rounded-lg border border-border bg-background p-3 text-[11px] font-mono text-muted-foreground whitespace-pre-wrap">
                      {maskedText}
                    </pre>
                  </div>
                )}
              </>
            ) : (
              <div className="flex items-center gap-2 text-emerald-400">
                <ShieldCheck className="h-4 w-4" />
                <span className="text-sm font-semibold">No PII detected</span>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
