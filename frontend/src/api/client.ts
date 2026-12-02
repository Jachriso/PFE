/**
 * Typed client of the Django API. The types (schema.d.ts) are generated from the
 * OpenAPI schema of the backend: `npm run gen:api` after a change in the API.
 *
 * Two ways to authenticate, chosen automatically:
 *  - web app: session cookie of Django + CSRF token (header X-CSRFToken);
 *  - mobile app (Capacitor): session token of django-allauth (header X-Session-Token).
 */
import { Capacitor } from "@capacitor/core";
import createClient, { type Middleware } from "openapi-fetch";

import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

// Web: empty = same address as the front (Vite proxy in development).
// Mobile build (`--mode mobile`): Django seen from the Android emulator, unless VITE_API_URL is set
// in frontend/.env.mobile (e.g. http://192.168.1.20:8000 for a phone on the same Wi-Fi).
const DEFAULT_API_URL = import.meta.env.MODE === "mobile" ? "http://10.0.2.2:8000" : "";
export const API_URL = (import.meta.env.VITE_API_URL || DEFAULT_API_URL).replace(/\/$/, "");
export const IS_NATIVE = Capacitor.isNativePlatform();

const TOKEN_KEY = "cabas.sessionToken";

export const sessionToken = {
  get: (): string | null => localStorage.getItem(TOKEN_KEY),
  set: (token: string | null) => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  },
};

function getCookie(name: string): string | null {
  const match = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

const SAFE_METHODS = ["GET", "HEAD", "OPTIONS"];

export function authHeaders(method: string): Record<string, string> {
  if (IS_NATIVE) {
    const token = sessionToken.get();
    return token ? { "X-Session-Token": token } : {};
  }
  if (SAFE_METHODS.includes(method.toUpperCase())) return {};
  const csrf = getCookie("csrftoken");
  return csrf ? { "X-CSRFToken": csrf } : {};
}

export const credentials: RequestCredentials = IS_NATIVE ? "omit" : "include";

const authMiddleware: Middleware = {
  onRequest({ request }) {
    for (const [key, value] of Object.entries(authHeaders(request.method))) {
      request.headers.set(key, value);
    }
    return request;
  },
};

export const api = createClient<paths>({ baseUrl: API_URL, credentials });
api.use(authMiddleware);

/** Sets the CSRF cookie (web app only). Called once at start-up. */
export async function ensureCsrf() {
  if (IS_NATIVE) return;
  await fetch(`${API_URL}/api/csrf/`, { credentials }).catch(() => undefined);
}

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(status: number, data: unknown) {
    super(errorMessage(data, status));
    this.status = status;
    this.data = data;
  }
}

/** A readable message from a DRF or allauth error. */
export function errorMessage(data: unknown, status?: number): string {
  if (status === 0) return "Le serveur ne répond pas. Vérifiez votre connexion.";
  if (typeof data === "string" && data) return data;
  if (Array.isArray(data)) return data.map((item) => errorMessage(item)).join(" ");
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    if (Array.isArray(record.errors)) {
      return record.errors.map((e) => (e as { message?: string }).message ?? "").join(" ");
    }
    if (typeof record.detail === "string") return record.detail;
    const first = Object.values(record)[0];
    if (first !== undefined) return errorMessage(first);
  }
  if (status === 403 || status === 401) return "Connectez-vous pour continuer.";
  return "Une erreur est survenue. Réessayez dans un instant.";
}

/** Field errors of a DRF response: {"collection_point": ["..."]} -> {"collection_point": "..."} */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || !error.data || typeof error.data !== "object" || Array.isArray(error.data)) {
    return {};
  }
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(error.data as Record<string, unknown>)) {
    result[key] = errorMessage(value);
  }
  return result;
}

/** Returns the data of an openapi-fetch call, or throws an ApiError. */
export async function unwrap<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  let result;
  try {
    result = await call;
  } catch {
    throw new ApiError(0, null);
  }
  if (!result.response.ok) throw new ApiError(result.response.status, result.error);
  return result.data as T;
}
