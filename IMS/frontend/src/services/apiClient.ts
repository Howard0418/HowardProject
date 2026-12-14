/**
 * IMS REST API Client with HttpOnly Cookie credentials & automatic X-CSRF-Token injection.
 */

import type { ApiErrorPayload, ApiSuccess } from "./types";

let csrfTokenStore: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfTokenStore = token;
}

export function getCsrfToken(): string | null {
  return csrfTokenStore;
}

export class ApiRequestError extends Error {
  code: string;
  status: number;
  details: unknown[];

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message || "API 請求失敗");
    this.code = payload.code || "INTERNAL_ERROR";
    this.status = status;
    this.details = payload.details || [];
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<ApiSuccess<T>> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has("Content-Type") && method !== "GET") {
    headers.set("Content-Type", "application/json");
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && csrfTokenStore) {
    headers.set("X-CSRF-Token", csrfTokenStore);
  }

  const res = await fetch(path, {
    ...options,
    method,
    headers,
    credentials: "include"
  });

  const text = await res.text();
  const parsed = text ? JSON.parse(text) : {};

  if (!res.ok) {
    throw new ApiRequestError(
      res.status,
      parsed.error || { code: "HTTP_ERROR", message: `HTTP ${res.status}`, details: [] }
    );
  }
  return parsed as ApiSuccess<T>;
}

export const apiClient = {
  get: <T>(path: string) => request<T>(path, { method: "GET" }),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, {
      method: "POST",
      body: body instanceof FormData ? body : body !== undefined ? JSON.stringify(body) : undefined
    }),
  patch: <T>(path: string, body: unknown) =>
    request<T>(path, {
      method: "PATCH",
      body: JSON.stringify(body)
    }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" })
};
