import type {
  Facility,
  HealthResponse,
  RouteResult,
  SystemSnapshot,
} from "./types";

const configuredBase =
  import.meta.env.VITE_BACKEND_URL?.replace(/\/$/, "") ?? "";
export const backendBaseUrl = configuredBase;

async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${backendBaseUrl}${path}`, options);
  } catch (error) {
    throw new Error(
      `Backend unavailable: ${error instanceof Error ? error.message : "network error"}`,
    );
  }
  if (!response.ok) {
    throw new Error(
      `Backend request failed (${response.status}): ${await response.text()}`,
    );
  }
  const value: unknown = await response.json();
  if (typeof value !== "object" || value === null)
    throw new Error("Backend returned malformed JSON.");
  return value as T;
}

export const api = {
  health: (): Promise<HealthResponse> => requestJson("/health"),
  facility: (): Promise<Facility> => requestJson("/api/facility"),
  state: (): Promise<SystemSnapshot> => requestJson("/api/state"),
  route: (origin: string): Promise<RouteResult> =>
    requestJson(`/api/routes/${encodeURIComponent(origin)}`),
  reset: (): Promise<SystemSnapshot> =>
    requestJson("/api/reset", { method: "POST" }),
};

export function websocketUrl(): string {
  const source = backendBaseUrl || window.location.origin;
  const url = new URL(source);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/ws/dashboard";
  return url.toString();
}
