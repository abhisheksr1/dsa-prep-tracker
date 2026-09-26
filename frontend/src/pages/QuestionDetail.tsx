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
        <Link to="/questions">Questions</Link>
      </p>
      <div className="page-head">
        <div>
          <h1>{data.title}</h1>
          <p>
            <span className={`pill ${data.difficulty}`}>{data.difficulty}</span>
            {data.is_due ? <span className="pill due">Due</span> : null}
          </p>
        </div>
        <div className="row">
          <Link className="ghost button" to={`/questions/${data.id}/edit`}>
            Edit
          </Link>
          <button className="ghost" type="button" onClick={() => remove.mutate()}>
            Delete
          </button>
        </div>
      </div>
      <p>
        <a href={data.url} target="_blank" rel="noreferrer">
          Open on LeetCode
        </a>
      </p>
      <p className="muted">{data.tags.map((tag) => tag.name).join(" · ") || "No tags"}</p>
      <p className="muted">{data.companies.map((company) => company.name).join(" · ") || "No companies"}</p>
      {data.notes ? <blockquote>{data.notes}</blockquote> : null}
      <div className="stats">
        <div>
          <span>Next review</span>
          <strong>{formatWhen(data.review_state?.due_at ?? null)}</strong>
        </div>
        <div>
          <span>Repetitions</span>
          <strong>{data.review_state?.repetitions ?? 0}</strong>
        </div>
        <div>
          <span>Ease</span>
          <strong>{data.review_state?.ease.toFixed(2) ?? "2.50"}</strong>
        </div>
        <div>
          <span>Interval</span>
          <strong>{data.review_state ? `${data.review_state.interval_days}d` : "—"}</strong>
        </div>
      </div>
      <h2>Log this attempt</h2>
      <RatingButtons questionId={data.id} />
      <h2>History</h2>
      {data.recent_logs.length === 0 ? <p className="muted">No attempts yet. A Good rating schedules the next review for tomorrow.</p> : null}
      <ul className="list">
        {data.recent_logs.map((log) => (
          <li key={log.id} className="static">
            <div>
              <strong>{log.rating}</strong>
              <p className="muted">{log.notes || "No notes"}</p>
            </div>
            <span>
              {formatWhen(log.reviewed_at)} · {log.interval_after}d
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
