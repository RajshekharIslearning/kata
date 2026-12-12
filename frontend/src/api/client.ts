import type { ApiErrorDetail, ApiErrorEnvelope } from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];
  readonly requestId: string;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    details?: ApiErrorDetail[];
    requestId?: string;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code;
    this.details = params.details ?? [];
    this.requestId = params.requestId ?? "";
  }
}

interface ClientConfig {
  getToken: () => string | null;
  onUnauthorized?: () => void;
}

let clientConfig: ClientConfig = {
  getToken: () => null,
};

export function configureApiClient(next: Partial<ClientConfig>): void {
  clientConfig = { ...clientConfig, ...next };
}

function getBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return (configured || "http://localhost:8000").replace(/\/+$/, "");
}

export interface ApiRequestOptions extends RequestInit {
  skipUnauthorizedCallback?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const {
    skipUnauthorizedCallback = false,
    headers: initHeaders,
    ...rest
  } = options;
  const headers = new Headers(initHeaders);
  const token = clientConfig.getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (rest.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${getBaseUrl()}${path}`, {
      ...rest,
      headers,
    });
  } catch {
    throw new ApiError({
      status: 0,
      code: "NETWORK_ERROR",
      message: "Something went wrong. Please try again.",
    });
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const rawText = await response.text();
  let parsed: unknown = null;
  if (rawText) {
    try {
      parsed = JSON.parse(rawText) as unknown;
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && !skipUnauthorizedCallback) {
      clientConfig.onUnauthorized?.();
    }
    const envelope = parsed as Partial<ApiErrorEnvelope> | null;
    if (envelope?.error) {
      throw new ApiError({
        status: response.status,
        code: envelope.error.code,
        message: envelope.error.message,
        details: envelope.error.details ?? [],
        requestId: envelope.error.request_id ?? "",
      });
    }
    throw new ApiError({
      status: response.status,
      code: response.status >= 500 ? "INTERNAL_ERROR" : "HTTP_ERROR",
      message: "Something went wrong. Please try again.",
    });
  }

  return parsed as T;
}
