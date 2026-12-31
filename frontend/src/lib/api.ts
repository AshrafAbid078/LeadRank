export type Session = {
  role: "anonymous" | "registered" | "demo";
  owner_id: string | null;
  csrf_token: string;
  expires_at: string;
};

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch("/api/v1" + path, {
    ...options,
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      ...(options.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });
  if (!response.ok) {
    let message = "The service could not complete this request.";
    try {
      const error = await response.json();
      if (typeof error.detail === "string") message = error.detail;
    } catch {
      // A proxy outage may return a non-JSON response.
    }
    throw new Error(message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function session(): Promise<Session> {
  return api<Session>("/auth/session");
}

export async function mutate<T>(
  path: string,
  data?: unknown,
  method = "POST",
  revision?: number,
  requestKey = crypto.randomUUID(),
): Promise<T> {
  const current = await session();
  return api<T>(path, {
    method,
    headers: {
      "X-CSRF-Token": current.csrf_token,
      "Idempotency-Key": requestKey,
      ...(revision === undefined ? {} : { "If-Match": String(revision) }),
    },
    body:
      data === undefined
        ? undefined
        : data instanceof FormData
          ? data
          : JSON.stringify(data),
  });
}
