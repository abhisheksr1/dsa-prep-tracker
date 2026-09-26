import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Question } from "../api/types";
import { RatingButtons } from "../components/RatingButtons";

export function DueToday() {
  const due = useQuery({ queryKey: ["due"], queryFn: () => api<Question[]>("/api/reviews/due") });

  return (
    <section>
      <h1>Due today</h1>
      <p className="muted">Re-attempt these before looking at the old solution. The email digest points here.</p>
      {due.data?.length === 0 ? <p>Nothing is due. Solve something new, or wait for the next interval.</p> : null}
      <div className="stack">
        {due.data?.map((question) => (
          <article key={question.id} className="card">
            <div className="page-head">
              <div>
                <h2>
                  <Link to={`/questions/${question.id}`}>{question.title}</Link>
                </h2>
                <p className="muted">
                  {question.recent_logs[0]?.notes || question.notes || "No notes yet."}
                </p>
              </div>
              <a href={question.url} target="_blank" rel="noreferrer">
                LeetCode
              </a>
            </div>
            <RatingButtons questionId={question.id} />
          </article>
        ))}
      </div>
    </section>
  );
}
