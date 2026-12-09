import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, formatWhen } from "../api/client";
import type { Company, Question, Roadmap, RoadmapImportResult } from "../api/types";

function revisionDays(duration: number, count: 1 | 2): number[] {
  if (count === 1 || duration <= 1) return [duration];
  const midpoint = Math.max(1, Math.floor(duration / 2));
  if (midpoint >= duration) return [duration];
  return [midpoint, duration];
}

function formatDay(value: string | null): string {
  if (!value) return "";
  const [year, month, day] = value.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function RoadmapPage() {
  const queryClient = useQueryClient();
  const [companyId, setCompanyId] = useState("");
  const [addId, setAddId] = useState("");
  const [days, setDays] = useState(30);
  const [revisions, setRevisions] = useState<1 | 2>(2);
  const [importOpen, setImportOpen] = useState(false);
  const [importError, setImportError] = useState("");
  const [importResult, setImportResult] = useState<RoadmapImportResult | null>(null);
  const [scheduleError, setScheduleError] = useState("");
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/api/companies") });
  const questions = useQuery({ queryKey: ["questions", "all"], queryFn: () => api<Question[]>("/api/questions") });
  const roadmap = useQuery({
    queryKey: ["roadmap", companyId],
    queryFn: () => api<Roadmap>(`/api/companies/${companyId}/roadmap`),
    enabled: Boolean(companyId),
  });

  useEffect(() => {
    const schedule = roadmap.data?.schedule;
    if (!schedule?.duration_days) return;
    setDays(schedule.duration_days);
    setRevisions(schedule.revision_count === 1 ? 1 : 2);
  }, [companyId, roadmap.data?.schedule?.duration_days, roadmap.data?.schedule?.revision_count]);

  const save = useMutation({
    mutationFn: (questionIds: string[]) =>
      api<Roadmap>(`/api/companies/${companyId}/roadmap`, {
        method: "PUT",
        body: JSON.stringify({ question_ids: questionIds }),
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["roadmap", companyId] });
    },
  });

  const saveSchedule = useMutation({
    mutationFn: (body: { duration_days: number | null; revision_count: 1 | 2; restart?: boolean }) =>
      api<Roadmap>(`/api/companies/${companyId}/roadmap/schedule`, {
        method: "PUT",
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      setScheduleError("");
      await queryClient.invalidateQueries({ queryKey: ["roadmap", companyId] });
      await queryClient.invalidateQueries({ queryKey: ["questions"] });
    },
    onError: (error: Error) => setScheduleError(error.message),
  });

  const importCsv = useMutation({
    mutationFn: (file: File) => {
      const body = new FormData();
      body.append("file", file);
      return api<RoadmapImportResult>(`/api/companies/${companyId}/roadmap/import`, { method: "POST", body });
    },
    onSuccess: async (result) => {
      setImportError("");
      setImportResult(result);
      await queryClient.invalidateQueries();
    },
    onError: (error: Error) => {
      setImportResult(null);
      setImportError(error.message);
    },
  });

  const ids = roadmap.data?.items.map((item) => item.question.id) ?? [];
  const schedule = roadmap.data?.schedule;
  const safeDays = Number.isFinite(days) && days >= 1 ? Math.min(366, Math.floor(days)) : 1;
  const preview = revisionDays(safeDays, revisions);

  function move(index: number, direction: -1 | 1) {
    const next = [...ids];
    const target = index + direction;
    if (target < 0 || target >= next.length) return;
    const [item] = next.splice(index, 1);
    next.splice(target, 0, item);
    save.mutate(next);
  }

  function onImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("file");
    const file = input instanceof HTMLInputElement ? input.files?.[0] : undefined;
    if (!file) return;
    importCsv.mutate(file);
  }

  return (
    <section>
      <p className="eyebrow">Study plans</p>
      <h1>Company roadmaps</h1>
      <p className="muted">
        Order the problems for a company, give the plan a finish window, and choose one revision at the end or two
        (midpoint and end).
      </p>
      <label>
        Company
        <select
          value={companyId}
          onChange={(event) => {
            setCompanyId(event.target.value);
            setAddId("");
            setImportOpen(false);
            setImportResult(null);
            setImportError("");
          }}
        >
          <option value="">Choose a company</option>
          {companies.data?.map((company) => (
            <option key={company.id} value={company.id}>
              {company.name}
            </option>
          ))}
        </select>
      </label>
      {companyId ? (
        <>
          <article className="card panel schedule">
            <h2>Finish window</h2>
            <div className="schedule-fields">
              <label>
                Days
                <input
                  type="number"
                  min={1}
                  max={366}
                  value={days}
                  onChange={(event) => setDays(Number(event.target.value))}
                />
              </label>
              <fieldset className="choice">
                <legend>Revisions during the window</legend>
                <label className="check">
                  <input
                    type="radio"
                    name="revisions"
                    checked={revisions === 1}
                    onChange={() => setRevisions(1)}
                  />
                  Once, on the last day
                </label>
                <label className="check">
                  <input
                    type="radio"
                    name="revisions"
                    checked={revisions === 2}
                    onChange={() => setRevisions(2)}
                  />
                  Twice, midpoint and last day
                </label>
              </fieldset>
            </div>
            <p className="muted">
              {preview.length === 1
                ? `First attempts are spread across the ${safeDays} days. One revision on day ${preview[0]}.`
                : `First attempts are spread before day ${preview[0]}. One revision on day ${preview[0]}, and one on day ${preview[1]}.`}
            </p>
            {schedule?.started_on && schedule.ends_on ? (
              <p>
                This plan runs {formatDay(schedule.started_on)} to {formatDay(schedule.ends_on)}.
              </p>
            ) : (
              <p className="muted">No finish window yet. A first review is 3 days for Hard, 7 for Good, and 15 for Easy.</p>
            )}
            {scheduleError ? <p className="error">{scheduleError}</p> : null}
            <div className="actions">
              <button
                type="button"
                className="primary"
                disabled={!Number.isFinite(days) || days < 1 || days > 366 || saveSchedule.isPending}
                onClick={() => saveSchedule.mutate({ duration_days: days, revision_count: revisions })}
              >
                Save plan
              </button>
              {schedule?.duration_days ? (
                <>
                  <button
                    type="button"
                    className="ghost"
                    disabled={saveSchedule.isPending}
                    onClick={() =>
                      saveSchedule.mutate({ duration_days: days, revision_count: revisions, restart: true })
                    }
                  >
                    Restart today
                  </button>
                  <button
                    type="button"
                    className="ghost"
                    disabled={saveSchedule.isPending}
                    onClick={() => saveSchedule.mutate({ duration_days: null, revision_count: revisions })}
                  >
                    Use normal reviews
                  </button>
                </>
              ) : null}
            </div>
          </article>
          <div className="actions">
            <button type="button" className="ghost" onClick={() => setImportOpen((open) => !open)}>
              Import CSV
            </button>
          </div>
          {importOpen ? (
            <form className="card form import-panel" onSubmit={onImport}>
              <p className="muted">
                Columns title, url, and difficulty. Tags, companies, and notes are optional. Rows are added to this
                plan in file order, including problems already in your bank.
              </p>
              <input name="file" type="file" accept=".csv,text/csv" required />
              <div className="row">
                <button className="primary" type="submit" disabled={importCsv.isPending}>
                  {importCsv.isPending ? "Importing…" : "Import into plan"}
                </button>
              </div>
              {importError ? <p className="error">{importError}</p> : null}
              {importResult ? (
                <div>
                  <p>
                    Created {importResult.created}. Added {importResult.added}. Already on the plan{" "}
                    {importResult.skipped}.
                  </p>
                  {importResult.errors.length > 0 ? (
                    <ul className="import-errors">
                      {importResult.errors.map((item) => (
                        <li key={item.row}>
                          Row {item.row}: {item.message}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}
            </form>
          ) : null}
          <div className="picker">
            <select value={addId} onChange={(event) => setAddId(event.target.value)}>
              <option value="">Add a question</option>
              {questions.data
                ?.filter((question) => !ids.includes(question.id))
                .map((question) => (
                  <option key={question.id} value={question.id}>
                    {question.title}
                  </option>
                ))}
            </select>
            <button
              type="button"
              className="primary"
              disabled={!addId || save.isPending}
              onClick={() => {
                save.mutate([...ids, addId]);
                setAddId("");
              }}
            >
              Add
            </button>
          </div>
          <ol className="ordered">
            {roadmap.data?.items.map((item, index) => (
              <li key={item.question.id}>
                <span>
                  <span className="index">{index + 1}</span>
                  {item.question.title}
                  <span className={`pill ${item.question.difficulty}`}>{item.question.difficulty}</span>
                  {item.question.step ? <span className="pill">{item.question.step}</span> : null}
                  {item.question.is_due ? <span className="pill due">Due</span> : null}
                  <span className="muted">{formatWhen(item.question.due_at)}</span>
                </span>
                <span className="row">
                  <button type="button" className="ghost" onClick={() => move(index, -1)}>
                    Up
                  </button>
                  <button type="button" className="ghost" onClick={() => move(index, 1)}>
                    Down
                  </button>
                  <button
                    type="button"
                    className="ghost"
                    onClick={() => save.mutate(ids.filter((id) => id !== item.question.id))}
                  >
                    Remove
                  </button>
                </span>
              </li>
            ))}
          </ol>
          {roadmap.data?.items.length === 0 ? <p className="muted">This roadmap is empty.</p> : null}
        </>
      ) : null}
    </section>
  );
}
