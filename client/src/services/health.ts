export interface LivenessResponse {
  status: "ok";
  service: string;
  environment: string;
  version: string;
  timestamp: string;
}

export interface DependencyCheck {
  status: "up" | "down";
  latency_ms: number | null;
  detail: string;
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  service: string;
  environment: string;
  version: string;
  timestamp: string;
  checks: Record<string, DependencyCheck>;
}

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

function buildUrl(path: string): string {
  // In Vite dev mode without explicit override or matching proxy, relative paths hit Vite proxy cleanly.
  return API_BASE ? `${API_BASE}${path}` : path;
}

export async function fetchLiveness(): Promise<LivenessResponse> {
  const response = await fetch(buildUrl("/health"));
  if (!response.ok) {
    throw new Error(`Liveness check failed with HTTP ${response.status}`);
  }
  return (await response.json()) as LivenessResponse;
}

export async function fetchReadiness(): Promise<{ httpStatus: number; data: ReadinessResponse }> {
  const response = await fetch(buildUrl("/health/ready"));
  const data = (await response.json()) as ReadinessResponse;
  return { httpStatus: response.status, data };
}
