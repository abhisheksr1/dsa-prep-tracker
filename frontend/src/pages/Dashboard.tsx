import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import type { HeatCell, Summary, TagMastery } from "../api/types";

export function Dashboard() {
  const summary = useQuery({ queryKey: ["summary"], queryFn: () => api<Summary>("/api/dashboard/summary") });
  const heatmap = useQuery({ queryKey: ["heatmap"], queryFn: () => api<HeatCell[]>("/api/dashboard/heatmap") });
  const tags = useQuery({ queryKey: ["mastery"], queryFn: () => api<TagMastery[]>("/api/dashboard/tags") });
  const cells = heatmap.data ?? [];
  const pad = cells.length ? new Date(`${cells[0].date}T00:00:00`).getDay() : 0;
  const padded: Array<HeatCell | null> = [...Array.from({ length: pad }, () => null), ...cells];

  return (
    <section>
      <p className="eyebrow">Progress</p>
      <h1>Your practice</h1>
      <p className="muted">Solved problems, review streak, and how well each topic is sticking.</p>
      <div className="stats">
        <div className="stat easy">
          <span>Solved</span>
          <strong>{summary.data?.solved_count ?? "—"}</strong>
        </div>
        <div className="stat due">
          <span>Due today</span>
          <strong>{summary.data?.due_today ?? "—"}</strong>
        </div>
        <div className="stat streak">
          <span>Current streak</span>
          <strong>{summary.data?.current_streak ?? "—"}</strong>
        </div>
        <div className="stat best">
          <span>Longest streak</span>
          <strong>{summary.data?.longest_streak ?? "—"}</strong>
        </div>
      </div>
      <article className="card panel heat-card">
        <h2>Activity</h2>
        <div className="heatmap" aria-label="Review activity">
          {padded.map((cell, index) => (
            <span
              key={cell?.date ?? `pad-${index}`}
              className={`heat heat-${cell ? Math.min(cell.count, 3) : "pad"}`}
              title={cell ? `${cell.date}: ${cell.count}` : ""}
            />
          ))}
        </div>
        <div className="legend">
          <span>Less</span>
          <span className="heat heat-0" />
          <span className="heat heat-1" />
          <span className="heat heat-2" />
          <span className="heat heat-3" />
          <span>More</span>
        </div>
      </article>
      <article className="card panel">
        <h2>Topic mastery</h2>
        {tags.data?.length === 0 ? <p className="muted">Tag a question to see mastery here.</p> : null}
        <ul className="mastery">
          {tags.data?.map((tag) => (
            <li key={tag.tag_id}>
              <div className="page-head">
                <strong>{tag.name}</strong>
                <span className="muted">
                  {tag.mastered}/{tag.total} mastered · {Math.round(tag.score * 100)}%
                </span>
              </div>
              <div className="bar">
                <span style={{ width: `${Math.round(tag.score * 100)}%` }} />
              </div>
              <p className="muted">{tag.learning} still learning</p>
            </li>
          ))}
        </ul>
      </article>
    </section>
  );
}
