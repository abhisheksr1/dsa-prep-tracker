import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { api, setToken } from "../api/client";
import type { User } from "../api/types";

export function Login() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = useMutation({
    mutationFn: async () => {
      if (mode === "register") {
        await api<User>("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
      }
      const token = await api<{ access_token: string }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setToken(token.access_token);
    },
    onSuccess: () => navigate("/questions"),
    onError: (err: Error) => setError(err.message),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    submit.mutate();
  }

  return (
    <div className="auth">
      <form className="card auth-card" onSubmit={onSubmit}>
        <p className="eyebrow">Solo practice log</p>
        <h1>Remember the pattern, not the solution.</h1>
        <p className="muted">Log a solve, then come back when the schedule says the idea is due again.</p>
        <label>
          Email
          <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required />
        </label>
        <label>
          Password
          <input
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            type="password"
            minLength={8}
            required
          />
        </label>
        {error ? <p className="error">{error}</p> : null}
        <button className="primary" type="submit" disabled={submit.isPending}>
          {mode === "login" ? "Log in" : "Create account"}
        </button>
        <button
          type="button"
          className="text"
          onClick={() => setMode(mode === "login" ? "register" : "login")}
        >
          {mode === "login" ? "Need an account? Register" : "Already registered? Log in"}
        </button>
      </form>
    </div>
  );
}
