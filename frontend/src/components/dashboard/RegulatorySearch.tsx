"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { BookOpen, Search, Loader2, ChevronDown, FileText } from "lucide-react";
import { searchRegulations } from "@/lib/api";
import { cn } from "@/lib/utils";

export function RegulatorySearch() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  async function handleSearch() {
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await searchRegulations(query);
      setResults(res.results || []);
    } catch {
      setResults([]);
    } finally {
      setLoading(false);
      setSearched(true);
    }
  }

  return (
    <Card className="border-border/50 bg-card/50 backdrop-blur">
      <CardHeader className="pb-3">
        <CardTitle className="text-sm font-medium text-muted-foreground flex items-center gap-2">
          <BookOpen className="h-4 w-4" />
          Regulatory Knowledge Base (RAG)
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-xs text-muted-foreground">
          Search across DPDP Act 2023, RBI Guidelines, and SEBI compliance requirements.
        </p>
        <div className="flex gap-2">
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            placeholder="e.g., data retention, encryption standards, consent..."
            className="text-xs bg-background"
          />
          <Button onClick={handleSearch} disabled={loading || !query.trim()} size="sm" className="gap-1.5 shrink-0">
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Search className="h-3.5 w-3.5" />}
            Search
          </Button>
        </div>

        {searched && (
          <div className="space-y-2">
            {results.length > 0 ? (
              results.map((r, i) => (
                <ResultItem key={i} result={r} />
              ))
            ) : (
              <p className="text-xs text-muted-foreground py-4 text-center">No results found. Try different keywords.</p>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function ResultItem({ result }: { result: any }) {
  const [open, setOpen] = useState(false);
  const relevance = Math.round((result.relevance || 0) * 100);

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger asChild>
        <button className="w-full flex items-center gap-3 rounded-lg border border-transparent hover:border-border hover:bg-accent/50 px-3 py-2.5 text-left transition-all">
          <FileText className="h-4 w-4 text-primary shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-foreground capitalize">{(result.source || "").replace(/_/g, " ")}</p>
            <p className="text-[10px] text-muted-foreground">Relevance: {relevance}%</p>
          </div>
          <div className="h-1.5 w-16 rounded-full bg-muted overflow-hidden shrink-0">
            <div className="h-full rounded-full bg-primary" style={{ width: `${relevance}%` }} />
          </div>
          <ChevronDown className={cn("h-3.5 w-3.5 text-muted-foreground transition-transform", open && "rotate-180")} />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <div className="mx-3 mb-2 rounded-lg border border-border bg-background p-3">
          <pre className="text-[11px] text-muted-foreground whitespace-pre-wrap font-mono leading-relaxed">
            {result.text}
          </pre>
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}
