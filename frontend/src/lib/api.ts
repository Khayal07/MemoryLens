import type {
  CatalogItem,
  Collection,
  DailyState,
  MapResponse,
  SearchResponse,
  SearchSummary,
  Tokens,
  UsageResponse,
  User,
} from "./types";

const BASE = "/api/v1";
export const TOKEN_KEY = "memorylens.tokens";

export const getTokens = (): Tokens | null => parseTokens(localStorage.getItem(TOKEN_KEY));

export function parseTokens(stored: string | null): Tokens | null {
  try {
    return JSON.parse(stored ?? "null") as Tokens | null;
  } catch {
    return null;
  }
}

/** The id of the user the tokens were made for. Only to notice that someone else signed in:
 *  the server is the one that checks them. */
export function userIn(tokens: Tokens | null): string | null {
  try {
    const payload = tokens!.access_token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return (JSON.parse(atob(payload)) as { sub: string }).sub;
  } catch {
    return null;
  }
}

export function setTokens(tokens: Tokens): void {
  localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
}

export function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  code: string;
  status: number;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

export const SESSION_EXPIRED_EVENT = "memorylens:session-expired";

// Many requests can fail at once with an expired token. They share one refresh.
let refreshing: Promise<void> | null = null;

function refreshTokens(): Promise<void> {
  refreshing ??= renewTokens().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function renewTokens(): Promise<void> {
  const refresh_token = getTokens()?.refresh_token;
  const resp = await fetch(`${BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token }),
  }).catch(() => null);
  const tokens = resp?.ok ? ((await resp.json().catch(() => null)) as Tokens | null) : null;
  // The user signed out meanwhile, or another tab was faster. Leave that as it is.
  if (getTokens()?.refresh_token !== refresh_token) return;
  if (resp?.status === 401) {
    clearTokens();
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    throw new ApiError(401, "session_expired", "Please sign in again.");
  }
  // Busy or down: the session itself may still be fine.
  if (!tokens) throw new ApiError(503, "unavailable", "The server is busy.");
  setTokens(tokens);
}

/** The server sleeps while nobody uses the site. Called when a visitor arrives, so that it is
 *  awake by the time they sign in. */
export function wakeUp(): void {
  void fetch(`${BASE}/health`).catch(() => null);
}

/** Replies without a JSON error come from the hosting, not from our API. */
const codeOf = (status: number) => ([502, 503, 504].includes(status) ? "unavailable" : "error");

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const user = userIn(getTokens());

  /** Sends the request as the user who started it. If they signed out before the reply
   *  came, nobody gets it. */
  async function send(): Promise<Response> {
    stopIfUserChanged();
    const token = getTokens()?.access_token;
    const headers: Record<string, string> = { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const resp = await fetch(`${BASE}${path}`, { ...options, headers });
    stopIfUserChanged();
    return resp;
  }
  function stopIfUserChanged(): void {
    if (user && userIn(getTokens()) !== user) {
      throw new ApiError(401, "signed_out", "Signed out.");
    }
  }

  let resp = await send();
  // A 401 from login or register is about the password, not the token.
  const aboutPassword = path === "/auth/login" || path === "/auth/register";
  if (resp.status === 401 && !aboutPassword && getTokens()) {
    await refreshTokens();
    resp = await send();
  }

  if (resp.status === 204) return undefined as T;

  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    const err = data?.error ?? {};
    throw new ApiError(resp.status, err.code ?? codeOf(resp.status), err.message ?? "Something went wrong.");
  }
  return data as T;
}

export const api = {
  search: (category: string, query: string, language: string) =>
    request<SearchResponse>("/search", {
      method: "POST",
      body: JSON.stringify({ category, query, language }),
    }),

  register: (email: string, password: string) =>
    request<Tokens>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  login: (email: string, password: string) =>
    request<Tokens>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<User>("/auth/me"),

  history: () => request<SearchSummary[]>("/searches"),

  pastSearch: (id: string) => request<SearchResponse>(`/searches/${encodeURIComponent(id)}`),

  similar: (itemId: number) => request<CatalogItem[]>(`/items/${itemId}/similar`),

  collections: () => request<Collection[]>("/collections"),

  createCollection: (name: string) =>
    request<Collection>("/collections", { method: "POST", body: JSON.stringify({ name }) }),

  renameCollection: (id: number, name: string) =>
    request<Collection>(`/collections/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name }),
    }),

  deleteCollection: (id: number) =>
    request<void>(`/collections/${id}`, { method: "DELETE" }),

  addToCollection: (id: number, itemId: number) =>
    request<void>(`/collections/${id}/items`, {
      method: "POST",
      body: JSON.stringify({ item_id: itemId }),
    }),

  removeFromCollection: (id: number, itemId: number) =>
    request<void>(`/collections/${id}/items/${itemId}`, { method: "DELETE" }),

  feedback: (searchId: number, itemId: number, vote: 1 | -1) =>
    request<void>("/feedback", {
      method: "POST",
      body: JSON.stringify({ search_id: searchId, item_id: itemId, vote }),
    }),

  createShare: (searchId: number) =>
    request<{ token: string }>(`/searches/${searchId}/share`, { method: "POST" }),

  getShared: (token: string) => request<SearchResponse>(`/share/${encodeURIComponent(token)}`),

  usage: () => request<UsageResponse>("/analytics"),

  map: () => request<MapResponse>("/constellation"),

  daily: () => request<DailyState>("/challenge/today"),

  guess: (number: number, guess: string) =>
    request<DailyState>("/challenge/guess", {
      method: "POST",
      body: JSON.stringify({ number, guess }),
    }),
};
