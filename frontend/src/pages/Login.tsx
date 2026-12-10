import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ApiError, api, setToken } from "../api/client";
import { ThemeToggle } from "../theme";

export function Login() {
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [canResend, setCanResend] = useState(false);
  const [resendNote, setResendNote] = useState("");

  const resend = useMutation({
    mutationFn: async () => {
      const body = await api<{ detail: string }>("/api/auth/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      return body.detail;
    },
    onSuccess: (detail) => setResendNote(detail),
    onError: (err: Error) => setError(err.message),
  });

  const submit = useMutation({
    mutationFn: async () => {
      if (mode === "register") {
        const body = await api<{ detail: string }>("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        return body.detail;
      }
      const token = await api<{ access_token: string }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setToken(token.access_token);
      return "";
    },
    onSuccess: (detail) => {
      if (mode === "register") {
        setNotice(detail);
        setCanResend(true);
        return;
      }
      navigate("/questions");
    },
    onError: (err: Error) => {
      setError(err.message);
      setCanResend(err instanceof ApiError && err.status === 403);
    },
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setResendNote("");
    submit.mutate();
  }

  function showLogin() {
    setMode("login");
    setNotice("");
    setError("");
    setCanResend(false);
    setResendNote("");
  }

  return (
    <div className="auth">
      <div className="auth-brand">
        <div className="brand">
          <span className="logo-mark" aria-hidden="true">
            {"</>"}
          </span>
          <span>
            <strong>DSA Prep</strong>
            <small>Practice tracker</small>
          </span>
        </div>
        <h1>Remember the pattern, not the solution.</h1>
        <p className="muted">Log a solve, then come back when the schedule says the idea is due again.</p>
        <ul className="auth-points">
          <li>A problem list with difficulty, topics, and review dates</li>
          <li>A daily queue, the way a study plan keeps you honest</li>
          <li>Streaks and topic mastery from the reviews you log</li>
        </ul>
      </div>
      <form className="card auth-card" onSubmit={onSubmit}>
        <div className="auth-top">
          <p className="eyebrow">{notice ? "Confirm email" : mode === "login" ? "Welcome back" : "Create account"}</p>
          <ThemeToggle compact />
        </div>
        {notice ? (
          <>
            <h2>Check your email</h2>
            <p>{notice}</p>
            <p className="muted">The link was sent to {email}. It expires in 24 hours.</p>
            {resendNote ? <p className="muted">{resendNote}</p> : null}
            {error ? <p className="error">{error}</p> : null}
            <button className="primary" type="button" onClick={() => resend.mutate()} disabled={resend.isPending}>
              Resend link
            </button>
            <button type="button" className="text" onClick={showLogin}>
              Back to log in
            </button>
          </>
        ) : (
          <>
            <h2>{mode === "login" ? "Log in" : "Start tracking"}</h2>
            <label>
              Email
              <input
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                type="email"
                autoComplete="email"
                required
              />
            </label>
            <label>
              Password
              <input
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                type="password"
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                minLength={8}
                required
              />
            </label>
            {error ? <p className="error">{error}</p> : null}
            {resendNote ? <p className="muted">{resendNote}</p> : null}
            {canResend ? (
              <button className="text" type="button" onClick={() => resend.mutate()} disabled={resend.isPending}>
                Resend confirmation link
              </button>
            ) : null}
            <button className="primary" type="submit" disabled={submit.isPending}>
              {mode === "login" ? "Log in" : "Create account"}
            </button>
            <button
              type="button"
              className="text"
              onClick={() => {
                setMode(mode === "login" ? "register" : "login");
                setError("");
                setCanResend(false);
                setResendNote("");
              }}
            >
              {mode === "login" ? "Need an account? Register" : "Already registered? Log in"}
            </button>
          </>
        )}
      </form>
    </div>
  );
}
