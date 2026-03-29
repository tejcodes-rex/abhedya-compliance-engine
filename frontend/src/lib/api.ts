const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function runScan(infraData?: object): Promise<any> {
  const res = await fetch(`${API_BASE}/api/scan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: infraData ? JSON.stringify({ infra_data: infraData }) : undefined,
  });
  if (!res.ok) throw new Error("Scan failed");
  return res.json();
}

export async function scanPII(text: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/pii/scan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  if (!res.ok) throw new Error("PII scan failed");
  return res.json();
}

export async function searchRegulations(query: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/regulatory/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });
  if (!res.ok) throw new Error("Search failed");
  return res.json();
}

export async function getInfrastructure(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/infrastructure`);
  if (!res.ok) throw new Error("Failed to load infrastructure");
  return res.json();
}

export async function getAuditTrail(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/audit`);
  if (!res.ok) throw new Error("No audit trail available");
  return res.json();
}

export async function healthCheck(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/api/health`);
    return res.ok;
  } catch {
    return false;
  }
}
