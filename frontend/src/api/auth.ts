/**
 * Accounts: JSON API of django-allauth in headless mode.
 * Web: /_allauth/browser/v1 (session cookie). Mobile app: /_allauth/app/v1 (session token).
 */
import { API_URL, ApiError, IS_NATIVE, authHeaders, credentials, sessionToken } from "./client";

const BASE = `${API_URL}/_allauth/${IS_NATIVE ? "app" : "browser"}/v1`;

type AllauthResponse = {
  status: number;
  meta?: { is_authenticated?: boolean; session_token?: string };
  errors?: { message: string; code: string; param?: string }[];
  data?: { flows?: { id: string }[] };
};

async function call(method: string, path: string, body?: unknown): Promise<AllauthResponse> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      credentials,
      headers: { "Content-Type": "application/json", ...authHeaders(method) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, null);
  }
  const json = (await response.json().catch(() => ({ status: response.status }))) as AllauthResponse;
  if (json.meta?.session_token) sessionToken.set(json.meta.session_token);
  return json;
}

function check(result: AllauthResponse, okStatuses = [200]) {
  if (!okStatuses.includes(result.status)) throw new ApiError(result.status, result);
  return result;
}

export async function login(email: string, password: string) {
  return check(await call("POST", "/auth/login", { email, password }));
}

/** Returns "done" when the account is ready, "verify_email" if an e-mail confirmation is required. */
export async function signup(email: string, password: string): Promise<"done" | "verify_email"> {
  const result = await call("POST", "/auth/signup", { email, password });
  if (result.status === 401 && result.data?.flows?.some((f) => f.id === "verify_email")) return "verify_email";
  check(result);
  return "done";
}

export async function logout() {
  await call("DELETE", "/auth/session").catch(() => undefined);
  sessionToken.set(null);
}

export async function requestPasswordReset(email: string) {
  return check(await call("POST", "/auth/password/request", { email }));
}

export async function resetPassword(key: string, password: string) {
  // 200: reset and logged in; 401: reset done, the user logs in again.
  return check(await call("POST", "/auth/password/reset", { key, password }), [200, 401]);
}

/** Error messages per field ("email", "password") from an allauth error. */
export function authFieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  const data = error.data as AllauthResponse | null;
  const result: Record<string, string> = {};
  for (const item of data?.errors ?? []) {
    const key = item.param ?? "form";
    result[key] = result[key] ? `${result[key]} ${item.message}` : item.message;
  }
  return result;
}
