"use client";

import { useState, useRef } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Upload,
  FileJson,
  X,
  CheckCircle2,
  AlertCircle,
  Server,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface InfraUploadProps {
  onScanWithInfra: (infraData: object) => void;
  scanning: boolean;
}

const SAMPLE_INFRA = {
  organization: "Custom Corp",
  industry: "fintech",
  assets: [
    {
      name: "main_db",
      asset_type: "database",
      tables: [
        {
          name: "users",
          columns: [
            { name: "email", pii: true, pii_type: "Email" },
            { name: "phone", pii: true, pii_type: "Phone" },
            { name: "aadhaar", pii: true, pii_type: "Aadhaar" },
          ],
          encryption: "none",
          issues: [
            "consent_given is NULL for 50,000 records",
            "No data purge policy - records from 2019 still present",
          ],
        },
      ],
      access_controls: {
        issues: ["No MFA enforced", "Service account has SUPERUSER privileges"],
      },
      backup: {
        cross_region_replication: true,
        issues: ["Data localization violation - replication to us-east-1"],
      },
    },
    {
      name: "api",
      asset_type: "api",
      endpoints: [
        {
          path: "/api/users/{id}",
          method: "GET",
          issues: ["Returns full Aadhaar number in response", "No rate limiting"],
        },
      ],
      logging: { issues: ["PII logged in plaintext in access logs"] },
    },
  ],
  network: {
    cdn: "global-cdn",
    issues: ["PII cached at global edge locations", "No MFA for VPN access"],
  },
};

export function InfraUpload({ onScanWithInfra, scanning }: InfraUploadProps) {
  const [jsonText, setJsonText] = useState("");
  const [parseError, setParseError] = useState("");
  const [parsedData, setParsedData] = useState<object | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleTextChange = (text: string) => {
    setJsonText(text);
    setParseError("");
    setParsedData(null);

    if (!text.trim()) return;

    try {
      const parsed = JSON.parse(text);
      if (!parsed.assets && !parsed.organization) {
        setParseError("JSON must contain 'assets' array or 'organization' field");
        return;
      }
      setParsedData(parsed);
    } catch (e: unknown) {
      if (e instanceof Error) {
        setParseError(`Invalid JSON: ${e.message}`);
      }
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      const text = ev.target?.result as string;
      setJsonText(text);
      handleTextChange(text);
    };
    reader.readAsText(file);
  };

  const loadSample = () => {
    const text = JSON.stringify(SAMPLE_INFRA, null, 2);
    setJsonText(text);
    handleTextChange(text);
  };

  const handleScan = () => {
    if (parsedData) {
      onScanWithInfra(parsedData);
    }
  };

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardContent className="p-4">
        <div className="flex items-center gap-2 mb-3">
          <Server className="h-4 w-4 text-primary" />
          <p className="text-sm font-medium text-muted-foreground">
            Custom Infrastructure Scan
          </p>
        </div>
        <p className="text-[11px] text-muted-foreground/70 mb-3">
          Paste or upload your infrastructure JSON to scan any environment.
          The agents will analyze it for compliance violations in real-time.
        </p>

        {/* Action buttons */}
        <div className="flex gap-2 mb-3">
          <Button
            variant="outline"
            size="sm"
            onClick={loadSample}
            className="text-xs gap-1.5"
          >
            <FileJson className="h-3 w-3" />
            Load Sample
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            className="text-xs gap-1.5"
          >
            <Upload className="h-3 w-3" />
            Upload JSON
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".json"
            onChange={handleFileUpload}
            className="hidden"
          />
          {jsonText && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => { setJsonText(""); setParsedData(null); setParseError(""); }}
              className="text-xs gap-1 ml-auto"
            >
              <X className="h-3 w-3" />
              Clear
            </Button>
          )}
        </div>

        {/* JSON Editor */}
        <textarea
          value={jsonText}
          onChange={(e) => handleTextChange(e.target.value)}
          placeholder='{"organization": "...", "assets": [...]}'
          className={cn(
            "w-full h-48 rounded-lg border bg-background px-3 py-2 font-mono text-[11px] text-muted-foreground",
            "placeholder:text-muted-foreground/40 focus:outline-none focus:ring-1 focus:ring-primary/50 resize-y",
            parseError ? "border-red-500/50" : parsedData ? "border-emerald-500/50" : "border-border"
          )}
        />

        {/* Status */}
        <div className="flex items-center justify-between mt-2">
          <div className="flex items-center gap-1.5">
            {parseError && (
              <>
                <AlertCircle className="h-3 w-3 text-red-400" />
                <span className="text-[10px] text-red-400">{parseError}</span>
              </>
            )}
            {parsedData && !parseError && (
              <>
                <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                <span className="text-[10px] text-emerald-400">
                  Valid JSON — {(parsedData as Record<string, unknown[]>).assets?.length || 0} assets detected
                </span>
              </>
            )}
          </div>
          <Button
            size="sm"
            disabled={!parsedData || scanning}
            onClick={handleScan}
            className="gap-1.5 text-xs"
          >
            <Server className="h-3 w-3" />
            Scan This Infrastructure
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
