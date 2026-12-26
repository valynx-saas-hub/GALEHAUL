import type {
  AnalyzeRequest,
  AnalyzeResponse,
  ApiErrorBody,
  HeatmapRequest,
  HeatmapResponse,
  PlaceSuggestion,
} from "../types/trip";

const ANALYZE_TIMEOUT_MS = 85_000;
const HEATMAP_TIMEOUT_MS = 85_000;
const HEALTH_TIMEOUT_MS = import.meta.env.PROD ? 45_000 : 12_000;
const HEALTH_ATTEMPTS = import.meta.env.PROD ? 5 : 2;
const HEALTH_RETRY_GAP_MS = 2_500;
const API_BASE = (import.meta.env.VITE_API_BASE ?? "").trim().replace(/\/$/, "");

export function apiBaseForDiagnostics(): string {
  return API_BASE || "(same origin — /api)";
}

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly field?: string;
  readonly retryAfter?: number;

  constructor(
    message: string,
    options: {
      status: number;
      code: string;
      field?: string;
      retryAfter?: number;
    },
  ) {
    super(message);
    this.name = "ApiError";
    this.status = options.status;
    this.code = options.code;
    this.field = options.field;
    this.retryAfter = options.retryAfter;
  }
}

export type HealthStatus = {
  ok: boolean;
  routingConfigured: boolean;
};

export async function checkHealth(signal?: AbortSignal): Promise<HealthStatus> {
  let last: HealthStatus = { ok: false, routingConfigured: false };
  for (let attempt = 0; attempt < HEALTH_ATTEMPTS; attempt += 1) {
    last = await checkHealthOnce(signal);
    if (last.ok) {
      return last;
    }
    if (signal?.aborted) {
      throw new DOMException("Aborted", "AbortError");
    }
    if (attempt < HEALTH_ATTEMPTS - 1) {
      await wait(HEALTH_RETRY_GAP_MS, signal);
    }
  }
  return last;
}

async function checkHealthOnce(signal?: AbortSignal): Promise<HealthStatus> {
  const fail: HealthStatus = { ok: false, routingConfigured: false };
  try {
    const response = await fetchWithTimeout(apiUrl("/api/health"), {
      signal,
      timeoutMs: HEALTH_TIMEOUT_MS,
    });
    if (!response.ok) {
      return fail;
    }
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      return fail;
    }
    const body = (await response.json()) as {
      status?: string;
      routing_configured?: boolean;
    };
    if (body.status !== "ok") {
      return fail;
    }
    return {
      ok: true,
      routingConfigured: body.routing_configured !== false,
    };
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    return fail;
  }
}

export async function suggestPlaces(
  query: string,
  country: string,
  signal?: AbortSignal,
): Promise<PlaceSuggestion[]> {
  const params = new URLSearchParams({ q: query });
  if (country) {
    params.set("country", country);
  }
  try {
    const response = await fetchWithTimeout(
      apiUrl(`/api/v1/places/suggest?${params.toString()}`),
      { signal, timeoutMs: 8_000 },
    );
    if (!response.ok) {
      return [];
    }
    const body = (await response.json()) as { places?: PlaceSuggestion[] };
    return body.places ?? [];
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    return [];
  }
}

export async function analyzeTrip(
  payload: AnalyzeRequest,
  signal?: AbortSignal,
): Promise<AnalyzeResponse> {
  try {
    return await postAnalyze(payload, signal);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    if (error instanceof ApiError && (error.status === 0 || error.status === 503)) {
      await wait(700, signal);
      return postAnalyze(payload, signal);
    }
    throw error;
  }
}

export async function fetchHeatmap(
  payload: HeatmapRequest,
  signal?: AbortSignal,
): Promise<HeatmapResponse> {
  try {
    return await postHeatmap(payload, signal);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    if (error instanceof ApiError && (error.status === 0 || error.status === 503)) {
      await wait(700, signal);
      return postHeatmap(payload, signal);
    }
    throw error;
  }
}

async function postHeatmap(
  payload: HeatmapRequest,
  signal?: AbortSignal,
): Promise<HeatmapResponse> {
  let response: Response;
  try {
    response = await fetchWithTimeout(apiUrl("/api/v1/trips/heatmap"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
      timeoutMs: HEATMAP_TIMEOUT_MS,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError(
      "Corridor weather did not load. Routes are still usable. Retry the heatmap.",
      { status: 0, code: "network_error" },
    );
  }

  const retryAfterHeader = response.headers.get("Retry-After");
  const retryAfter = retryAfterHeader ? Number(retryAfterHeader) : undefined;
  if (!response.ok) {
    const body = await readError(response);
    throw new ApiError(messageForStatus(response.status, body, retryAfter), {
      status: response.status,
      code: body?.error.code ?? `http_${response.status}`,
      field: body?.error.field,
      retryAfter: Number.isFinite(retryAfter) ? retryAfter : undefined,
    });
  }

  try {
    const body = (await response.json()) as HeatmapResponse;
    if (!body?.hours || body.hours.length === 0) {
      throw new Error("incomplete");
    }
    return body;
  } catch {
    throw new ApiError(
      "The heatmap service returned an unreadable result. Routes are still usable.",
      { status: 502, code: "bad_payload" },
    );
  }
}

async function postAnalyze(
  payload: AnalyzeRequest,
  signal?: AbortSignal,
): Promise<AnalyzeResponse> {
  let response: Response;
  try {
    response = await fetchWithTimeout(apiUrl("/api/v1/trips/analyze"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
      timeoutMs: ANALYZE_TIMEOUT_MS,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError(
      "The analysis service did not respond. If this is a hosted demo, wait for the backend to wake, then retry.",
      { status: 0, code: "network_error" },
    );
  }

  const retryAfterHeader = response.headers.get("Retry-After");
  const retryAfter = retryAfterHeader ? Number(retryAfterHeader) : undefined;

  if (!response.ok) {
    const body = await readError(response);
    throw new ApiError(messageForStatus(response.status, body, retryAfter), {
      status: response.status,
      code: body?.error.code ?? `http_${response.status}`,
      field: body?.error.field,
      retryAfter: Number.isFinite(retryAfter) ? retryAfter : undefined,
    });
  }

  try {
    const body = (await response.json()) as AnalyzeResponse;
    if (!body?.routes || !body.recommendation || !body.resolved) {
      throw new Error("incomplete");
    }
    return body;
  } catch {
    throw new ApiError(
      "The analysis service returned an unreadable result. Retry the same trip.",
      { status: 502, code: "bad_payload" },
    );
  }
}

async function fetchWithTimeout(
  input: string,
  options: RequestInit & { timeoutMs: number },
): Promise<Response> {
  const { timeoutMs, signal, ...rest } = options;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort);
  try {
    return await fetch(input, { ...rest, signal: controller.signal });
  } catch (error) {
    if (signal?.aborted) {
      throw error;
    }
    if (controller.signal.aborted) {
      throw new ApiError("The analysis request timed out. Retry the same trip.", {
        status: 0,
        code: "timeout",
      });
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", onAbort);
  }
}

function wait(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      window.clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    });
  });
}

async function readError(response: Response): Promise<ApiErrorBody | null> {
  try {
    const body = (await response.json()) as ApiErrorBody;
    if (body?.error?.message) {
      return body;
    }
    return null;
  } catch {
    return null;
  }
}

function messageForStatus(
  status: number,
  body: ApiErrorBody | null,
  retryAfter?: number,
): string {
  if (status === 429) {
    const waitFor =
      retryAfter && retryAfter > 0
        ? ` Wait about ${retryAfter} seconds.`
        : " Wait a minute, then retry.";
    return `Too many requests.${waitFor}`;
  }
  if (body?.error.message) {
    return body.error.message;
  }
  if (status === 503) {
    return "Routing or weather data is unavailable right now. Retry in a moment.";
  }
  return "The analysis request failed. Check the trip inputs and retry.";
}
