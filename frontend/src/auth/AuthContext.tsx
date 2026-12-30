import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ErrorNotice } from "../components/Notice";
import { api, ApiError, clearTokens, getTokens, SESSION_EXPIRED_EVENT, setTokens } from "../lib/api";
import type { Tokens, User } from "../lib/types";

type Session =
  | { status: "loading" | "guest"; user: null }
  | { status: "member"; user: User }
  | { status: "unreachable"; user: null; error: unknown };

type Auth = Session & {
  signIn: (tokens: Tokens) => Promise<void>;
  signOut: () => void;
  retry: () => void;
};

const Context = createContext<Auth | null>(null);
const GUEST: Session = { status: "guest", user: null };

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<Session>({ status: "loading", user: null });

  const load = useCallback(async () => {
    if (!getTokens()) return setSession(GUEST);
    try {
      setSession({ status: "member", user: await api.me() });
    } catch (error) {
      // Only a rejected token ends the session. A busy or unreachable server doesn't.
      const rejected = error instanceof ApiError && error.status === 401;
      if (rejected) clearTokens();
      setSession(rejected ? GUEST : { status: "unreachable", user: null, error });
    }
  }, []);

  const signOut = useCallback(() => {
    clearTokens();
    queryClient.clear(); // the next person on this computer must not see these answers
    setSession(GUEST);
  }, [queryClient]);

  useEffect(() => void load(), [load]);

  useEffect(() => {
    window.addEventListener(SESSION_EXPIRED_EVENT, signOut);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, signOut);
  }, [signOut]);

  async function signIn(tokens: Tokens) {
    setTokens(tokens);
    setSession({ status: "member", user: await api.me() });
  }

  return (
    <Context.Provider value={{ ...session, signIn, signOut, retry: () => void load() }}>
      {children}
    </Context.Provider>
  );
}

export function useAuth(): Auth {
  const auth = useContext(Context);
  if (!auth) throw new Error("useAuth must be used within AuthProvider");
  return auth;
}

/** Shows its content to signed-in users and sends everyone else to the login page. */
export function Private({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const { pathname } = useLocation();
  if (auth.status === "loading") return null;
  if (auth.status === "unreachable") return <ErrorNotice error={auth.error} retry={auth.retry} />;
  if (auth.status === "guest") return <Navigate to="/login" state={{ from: pathname }} replace />;
  return children;
}
