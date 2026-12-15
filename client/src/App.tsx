import { useCallback, useEffect, useState } from "react";
import { Activity, BookOpen, Database, RefreshCw, Server } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  fetchLiveness,
  fetchReadiness,
  type LivenessResponse,
  type ReadinessResponse,
} from "@/services/health";

interface HealthState {
  loading: boolean;
  liveness: LivenessResponse | null;
  readiness: ReadinessResponse | null;
  readinessHttpStatus: number | null;
  error: string | null;
}

export function App() {
  const [state, setState] = useState<HealthState>({
    loading: true,
    liveness: null,
    readiness: null,
    readinessHttpStatus: null,
    error: null,
  });

  const checkHealth = useCallback(async () => {
    setState((prev) => ({ ...prev, loading: true, error: null }));
    try {
      const [liveness, readinessResult] = await Promise.all([fetchLiveness(), fetchReadiness()]);
      setState({
        loading: false,
        liveness,
        readiness: readinessResult.data,
        readinessHttpStatus: readinessResult.httpStatus,
        error: null,
      });
    } catch (err) {
      setState({
        loading: false,
        liveness: null,
        readiness: null,
        readinessHttpStatus: null,
        error: err instanceof Error ? err.message : "Unable to reach backend service",
      });
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  return (
    <div className="min-h-screen flex flex-col bg-[#F8FAFC] text-[#0F172A]">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-white">
              <BookOpen className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight">
                Research Discovery &amp; Intelligence Platform
              </h1>
              <p className="text-xs text-slate-500">
                Phase 04 Foundation Shell · Powered by Official arXiv APIs
              </p>
            </div>
          </div>
          <Badge variant="neutral">Light Academic Theme</Badge>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-10 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">Platform Foundation Status</h2>
            <p className="mt-1 text-sm text-slate-600">
              Live connectivity and actual infrastructure readiness reported by the FastAPI backend.
            </p>
          </div>
          <Button onClick={() => void checkHealth()} disabled={state.loading}>
            <RefreshCw className={`h-4 w-4 ${state.loading ? "animate-spin" : ""}`} />
            {state.loading ? "Checking..." : "Re-check Readiness"}
          </Button>
        </div>

        {state.error && (
          <Card className="border-rose-200 bg-rose-50">
            <CardContent className="p-4 text-sm text-rose-800">
              <strong>Backend Communication Error:</strong> {state.error}
            </CardContent>
          </Card>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2">
                <Server className="h-4 w-4 text-primary" aria-hidden="true" />
                Backend Liveness (GET /health)
              </CardTitle>
              <Badge variant={state.liveness?.status === "ok" ? "success" : "danger"}>
                {state.loading
                  ? "Checking"
                  : state.liveness?.status === "ok"
                    ? "Online"
                    : "Offline"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-2 text-sm text-slate-600">
              <p>
                Service:{" "}
                <span className="font-medium text-slate-900">{state.liveness?.service ?? "—"}</span>
              </p>
              <p>
                Environment:{" "}
                <span className="font-mono text-xs text-slate-800">
                  {state.liveness?.environment ?? "—"}
                </span>
              </p>
              <p>
                Version:{" "}
                <span className="font-mono text-xs text-slate-800">
                  {state.liveness?.version ?? "—"}
                </span>
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-primary" aria-hidden="true" />
                Infrastructure Readiness (GET /health/ready)
              </CardTitle>
              <Badge
                variant={
                  state.readiness?.status === "ready"
                    ? "success"
                    : state.readiness?.status === "not_ready"
                      ? "warning"
                      : "neutral"
                }
              >
                {state.loading
                  ? "Checking"
                  : state.readiness
                    ? `${state.readiness.status} (HTTP ${state.readinessHttpStatus})`
                    : "Unknown"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              {state.readiness ? (
                Object.entries(state.readiness.checks).map(([name, check]) => (
                  <div
                    key={name}
                    className="flex items-center justify-between rounded-md border bg-slate-50 px-3 py-2"
                  >
                    <div className="flex items-center gap-2">
                      <Database className="h-4 w-4 text-slate-500" aria-hidden="true" />
                      <div>
                        <p className="font-medium capitalize text-slate-900">{name}</p>
                        <p className="text-xs text-slate-500">{check.detail}</p>
                      </div>
                    </div>
                    <Badge variant={check.status === "up" ? "success" : "danger"}>
                      {check.status === "up" && check.latency_ms !== null
                        ? `up (${check.latency_ms} ms)`
                        : check.status}
                    </Badge>
                  </div>
                ))
              ) : (
                <p className="text-slate-500">
                  {state.loading ? "Probing PostgreSQL and Redis..." : "No readiness telemetry."}
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </main>

      <footer className="border-t bg-white py-4 text-center text-xs text-slate-500">
        Thank you to arXiv for use of its open access interoperability. · Phase 04 Foundation Build
      </footer>
    </div>
  );
}

export default App;
