import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, formatWhen } from "../api/client";
import type { Question } from "../api/types";
import { RatingButtons } from "../components/RatingButtons";

export function QuestionDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const question = useQuery({
    queryKey: ["question", id],
    queryFn: () => api<Question>(`/api/questions/${id}`),
  });
  const remove = useMutation({
    mutationFn: () => api<void>(`/api/questions/${id}`, { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["questions"] });
      navigate("/questions");
    },
  });

  if (question.isLoading) return <p>Loading…</p>;
  if (!question.data) return <p>Question not found.</p>;
  const data = question.data;

  return (
    <section>
      <p className="eyebrow">
        <Link to="/questions">Problems</Link>
      </p>
      <div className="page-head">
        <div>
          <h1>{data.title}</h1>
          <p>
            <span className={`pill ${data.difficulty}`}>{data.difficulty}</span>
            {data.is_due ? <span className="pill due">Due</span> : <span className="pill easy">Solved</span>}
          </p>
        </div>
        <div className="row">
          <a className="primary button" href={data.url} target="_blank" rel="noreferrer">
            Open problem
          </a>
          <Link className="ghost button" to={`/questions/${data.id}/edit`}>
            Edit
          </Link>
          <button className="ghost danger" type="button" onClick={() => remove.mutate()}>
            Delete
          </button>
        </div>
      </div>
      <div className="detail-grid">
        <div className="stack">
          <article className="card">
            <h2>Topics</h2>
            <div className="topic-row">
              {data.tags.length === 0 ? <span className="muted">No tags</span> : null}
              {data.tags.map((tag) => (
                <span className="pill" key={tag.id}>
                  {tag.name}
                </span>
              ))}
            </div>
            <h2 className="section-gap">Companies</h2>
            <div className="topic-row">
              {data.companies.length === 0 ? <span className="muted">No companies</span> : null}
              {data.companies.map((company) => (
                <span className="pill" key={company.id}>
                  {company.name}
                </span>
              ))}
            </div>
            {data.notes ? <blockquote>{data.notes}</blockquote> : <p className="muted">No standing notes yet.</p>}
          </article>
          <article className="card">
            <h2>Submissions</h2>
            {data.recent_logs.length === 0 ? (
              <p className="muted">No attempts yet. A Good rating schedules the next review for tomorrow.</p>
            ) : null}
            <ul className="history">
              {data.recent_logs.map((log) => (
                <li key={log.id}>
                  <div>
                    <strong className={`diff ${log.rating === "again" ? "hard" : log.rating}`}>{log.rating}</strong>
                    <p className="muted">{log.notes || "No notes"}</p>
                  </div>
                  <span className="muted">
                    {formatWhen(log.reviewed_at)} · {log.interval_after}d
                  </span>
                </li>
              ))}
            </ul>
          </article>
        </div>
        <aside className="card review-panel">
          <h2>Review</h2>
          <div className="stats">
            <div className="stat">
              <span>Next review</span>
              <strong>{formatWhen(data.review_state?.due_at ?? null)}</strong>
            </div>
            <div className="stat easy">
              <span>Repetitions</span>
              <strong>{data.review_state?.repetitions ?? 0}</strong>
            </div>
            <div className="stat streak">
              <span>Ease</span>
              <strong>{data.review_state?.ease.toFixed(2) ?? "2.50"}</strong>
            </div>
            <div className="stat best">
              <span>Interval</span>
              <strong>{data.review_state ? `${data.review_state.interval_days}d` : "—"}</strong>
            </div>
          </div>
          <RatingButtons questionId={data.id} review={data.review_state} />
        </aside>
      </div>
    </section>
  );
}
