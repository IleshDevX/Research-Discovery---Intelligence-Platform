import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "@/App";

describe("App Foundation Shell", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders backend liveness and actual dependency readiness", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/health/ready")) {
        return new Response(
          JSON.stringify({
            status: "not_ready",
            service: "Research Discovery & Intelligence Platform",
            environment: "development",
            version: "0.1.0",
            timestamp: "2026-12-15T10:00:00Z",
            checks: {
              postgres: { status: "down", latency_ms: null, detail: "PostgreSQL unavailable" },
              redis: { status: "up", latency_ms: 1.5, detail: "Redis reachable" },
            },
          }),
          { status: 503, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(
        JSON.stringify({
          status: "ok",
          service: "Research Discovery & Intelligence Platform",
          environment: "development",
          version: "0.1.0",
          timestamp: "2026-12-15T10:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("Online")).toBeInTheDocument();
      expect(screen.getByText("not_ready (HTTP 503)")).toBeInTheDocument();
      expect(screen.getByText("PostgreSQL unavailable")).toBeInTheDocument();
      expect(screen.getByText("up (1.5 ms)")).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
