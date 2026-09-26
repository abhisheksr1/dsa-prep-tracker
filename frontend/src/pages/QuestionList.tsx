import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, formatWhen } from "../api/client";
import type { Question, Tag } from "../api/types";

export function QuestionList() {
  const [q, setQ] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [tag, setTag] = useState("");
  const [due, setDue] = useState(false);
  const tags = useQuery({ queryKey: ["tags"], queryFn: () => api<Tag[]>("/api/tags") });
  const questions = useQuery({
    queryKey: ["questions", q, difficulty, tag, due],
    queryFn: () => {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (difficulty) params.set("difficulty", difficulty);
      if (tag) params.set("tag", tag);
      if (due) params.set("due", "true");
      const query = params.toString();
      return api<Question[]>(`/api/questions${query ? `?${query}` : ""}`);
    },
  });

  return (
    <section>
      <div className="page-head">
        <div>
          <h1>Question bank</h1>
          <p className="muted">Problems you have solved, tagged, and tied to companies.</p>
        </div>
        <Link className="primary button" to="/questions/new">
          Add question
        </Link>
      </div>
      <div className="filters">
        <input placeholder="Search title" value={q} onChange={(event) => setQ(event.target.value)} />
        <select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
          <option value="">All difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
        <select value={tag} onChange={(event) => setTag(event.target.value)}>
          <option value="">All tags</option>
          {tags.data?.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
        <label className="check">
          <input type="checkbox" checked={due} onChange={(event) => setDue(event.target.checked)} />
          Due
        </label>
      </div>
      {questions.isLoading ? <p>Loading questions…</p> : null}
      {questions.data?.length === 0 ? <p className="muted">No questions yet. Add the first one you solved.</p> : null}
      <ul className="list">
        {questions.data?.map((question) => (
          <li key={question.id}>
            <Link to={`/questions/${question.id}`}>
              <div>
                <strong>{question.title}</strong>
                <p className="muted">
                  <span className={`pill ${question.difficulty}`}>{question.difficulty}</span>
                  {question.tags.map((item) => item.name).join(" · ")}
                </p>
              </div>
              <div className="meta">
                {question.is_due ? <span className="pill due">Due</span> : null}
                <span>{formatWhen(question.review_state?.due_at ?? null)}</span>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
