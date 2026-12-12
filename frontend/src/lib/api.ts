export const TASK1_URL = process.env.NEXT_PUBLIC_TASK1_URL || "http://localhost:8001";
export const TASK2_URL = process.env.NEXT_PUBLIC_TASK2_URL || "http://localhost:8002";
export const TASK3_URL = process.env.NEXT_PUBLIC_TASK3_URL || "http://localhost:8003";

export async function apiFetch<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error (${res.status}): ${text}`);
  }
  return (await res.json()) as T;
}
