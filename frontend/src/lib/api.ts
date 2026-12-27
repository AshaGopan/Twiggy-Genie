import { UserProfile, CartState, Order } from "../types/twiggy";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("twiggy_jwt");
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("twiggy_jwt", token);
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("twiggy_jwt");
}

export function getStoredProfile(): UserProfile | null {
  if (typeof window === "undefined") return null;
  const data = localStorage.getItem("twiggy_profile");
  if (!data) return null;
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}

export function setStoredProfile(profile: UserProfile): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("twiggy_profile", JSON.stringify(profile));
}

async function apiRequest(endpoint: string, options: RequestInit = {}): Promise<any> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> || {}),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = response.statusText;
    try {
      const errJson = await response.json();
      errorDetail = errJson.detail || JSON.stringify(errJson);
    } catch {
      // ignore
    }
    throw new Error(errorDetail || `API Error: ${response.status}`);
  }

  if (response.status === 204) return null;
  return response.json();
}

export async function signup(payload: {
  username: string;
  email: string;
  password: string;
  diet?: string;
  allergens?: string[];
  city?: string;
}): Promise<{ access_token: string; user_id: string }> {
  const data = await apiRequest("/api/auth/signup", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (data.access_token) {
    setToken(data.access_token);
  }
  return data;
}

export async function login(payload: { username: string; password: string }): Promise<{ access_token: string; user_id: string }> {
  const data = await apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (data.access_token) {
    setToken(data.access_token);
  }
  return data;
}

export async function getProfile(): Promise<UserProfile> {
  const profile = await apiRequest("/api/auth/profile", { method: "GET" });
  setStoredProfile(profile);
  return profile;
}

export async function updateProfile(payload: {
  diet?: string;
  allergens?: string[];
  city?: string;
}): Promise<UserProfile> {
  const profile = await apiRequest("/api/auth/profile", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
  setStoredProfile(profile);
  return profile;
}

export async function evalToken(payload: {
  diet: string;
  allergens: string[];
  city: string;
  budget?: number;
}): Promise<string> {
  const data = await apiRequest("/api/eval/token", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  const token = data.token;
  if (token) {
    setToken(token);
    const profile: UserProfile = {
      city: payload.city,
      diet: payload.diet,
      allergens: payload.allergens,
      budget: payload.budget || 500,
    };
    setStoredProfile(profile);
  }
  return token;
}

export async function getCart(): Promise<CartState> {
  return apiRequest("/api/cart", { method: "GET" });
}

export async function addToCart(payload: {
  dish_id: string;
  quantity?: number;
  special_instructions?: string;
}): Promise<CartState> {
  return apiRequest("/api/cart", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCartItem(cartItemId: string, quantity: number): Promise<CartState> {
  return apiRequest(`/api/cart/${cartItemId}`, {
    method: "PATCH",
    body: JSON.stringify({ quantity }),
  });
}

export async function removeCartItem(cartItemId: string): Promise<CartState> {
  return apiRequest(`/api/cart/${cartItemId}`, {
    method: "DELETE",
  });
}

export async function previewOrder(): Promise<any> {
  return apiRequest("/api/orders/preview", { method: "POST" });
}

export async function placeOrder(payload: {
  confirmation_id: string;
  high_value_confirmed?: boolean;
}): Promise<Order> {
  return apiRequest("/api/orders", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getOrders(): Promise<Order[]> {
  return apiRequest("/api/orders", { method: "GET" });
}

export async function trackOrder(orderId: string): Promise<Order> {
  return apiRequest(`/api/orders/${orderId}`, { method: "GET" });
}

export async function cancelOrder(orderId: string): Promise<Order> {
  return apiRequest(`/api/orders/${orderId}/cancel`, { method: "POST" });
}

export interface StreamChatParams {
  token: string;
  message: string;
  sessionId?: string | null;
  onToken?: (text: string) => void;
  onToolStart?: (toolName: string, input?: any) => void;
  onToolEnd?: (toolName: string, output?: any) => void;
  onDone?: (data: { reply: string; tool_calls: any[]; cart: CartState; session_id: string }) => void;
  onError?: (err: string) => void;
}

export async function streamChat({
  token,
  message,
  sessionId,
  onToken,
  onToolStart,
  onToolEnd,
  onDone,
  onError,
}: StreamChatParams): Promise<void> {
  try {
    const response = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`,
      },
      body: JSON.stringify({
        message,
        session_id: sessionId || undefined,
      }),
    });

    if (!response.ok) {
      let errText = response.statusText;
      try {
        const errJson = await response.json();
        errText = errJson.detail || JSON.stringify(errJson);
      } catch {
        // ignore
      }
      if (onError) onError(errText);
      return;
    }

    if (!response.body) {
      if (onError) onError("No response body for SSE stream");
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed.startsWith("data:")) continue;

        const dataStr = trimmed.substring(5).trim();
        if (!dataStr) continue;

        try {
          const parsed = JSON.parse(dataStr);
          const type = parsed.type;

          if (type === "token") {
            if (onToken && parsed.content) {
              onToken(parsed.content);
            }
          } else if (type === "tool_start") {
            if (onToolStart) {
              onToolStart(parsed.tool_name || parsed.name, parsed.input);
            }
          } else if (type === "tool_end") {
            if (onToolEnd) {
              onToolEnd(parsed.tool_name || parsed.name, parsed.output);
            }
          } else if (type === "done") {
            if (onDone) {
              onDone({
                reply: parsed.reply || "",
                tool_calls: parsed.tool_calls || [],
                cart: parsed.cart || { items: [], item_count: 0, subtotal: 0, delivery_fee: 0, taxes: 0, total: 0 },
                session_id: parsed.session_id || sessionId,
              });
            }
          } else if (type === "error") {
            if (onError) onError(parsed.detail || "Stream error");
          }
        } catch {
          // JSON parse error
        }
      }
    }
  } catch (err: any) {
    if (onError) onError(err.message || String(err));
  }
}

