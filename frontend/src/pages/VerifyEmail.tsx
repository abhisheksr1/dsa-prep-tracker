import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { ThemeToggle } from "../theme";

const started = new Set<string>();

export function VerifyEmail() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) {
      setError("This confirmation link is invalid or has expired.");
      return;
    }
    if (started.has(token)) return;
    started.add(token);
    api<{ detail: string }>("/api/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    })
      .then((body) => setMessage(body.detail))
      .catch((err: Error) => {
        started.delete(token);
        setError(err.message);
      });
  }, [token]);

  return (
    <div className="auth-single">
      <form className="card auth-card" onSubmit={(event) => event.preventDefault()}>
        <div className="auth-top">
          <p className="eyebrow">Confirm email</p>
          <ThemeToggle compact />
        </div>
        <h2>{message ? "Email confirmed" : error ? "Link not valid" : "Confirming your email"}</h2>
        {message ? <p>{message}</p> : null}
        {error ? <p className="error">{error}</p> : null}
        {!message && !error ? <p className="muted">Checking this confirmation link.</p> : null}
        <Link className="button primary" to="/login">
          Go to log in
        </Link>
      </form>
    </div>
  );
}
