import { FormEvent, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ApiError, api, formatWhen } from "../api/client";
import type { Company, Question, QuestionImportResult, Tag } from "../api/types";

async function resolveCompanyId(selectedId: string, typedName: string): Promise<string | undefined> {
  const name = typedName.trim();
  if (!name) return selectedId || undefined;
  try {
    const created = await api<Company>("/api/companies", { method: "POST", body: JSON.stringify({ name }) });
    return created.id;
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      const list = await api<Company[]>("/api/companies");
      const found = list.find((item) => item.name.toLowerCase() === name.toLowerCase());
      if (found) return found.id;
    }
    throw error;
  }
}

function MultiFilter({
  label,
  emptyLabel,
  items,
  selected,
  onChange,
}: {
  label: string;
  emptyLabel: string;
  items: { id: string; name: string }[];
  selected: string[];
  onChange: (ids: string[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const summary =
    selected.length === 0
      ? emptyLabel
      : selected.length === 1
        ? (items.find((item) => item.id === selected[0])?.name ?? `1 ${label.toLowerCase()}`)
        : `${selected.length} ${label.toLowerCase()}`;

  return (
    <div className={`multi-filter${open ? " open" : ""}`} ref={root}>
      <button
        type="button"
        className="multi-filter-button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {summary}
      </button>
      {open ? (
        <div className="multi-filter-menu" role="listbox" aria-multiselectable="true" aria-label={label}>
          {items.length === 0 ? <p className="muted">No {label.toLowerCase()} yet</p> : null}
          {items.map((item) => {
            const active = selected.includes(item.id);
            return (
              <label className="check" key={item.id}>
                <input
                  type="checkbox"
                  checked={active}
                  onChange={() =>
                    onChange(active ? selected.filter((id) => id !== item.id) : [...selected, item.id])
                  }
                />
                {item.name}
              </label>
            );
          })}
          <p className="muted">Includes problems that have every selection, even if they have others too</p>
          {selected.length > 0 ? (
            <button type="button" className="text" onClick={() => onChange([])}>
              Clear
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export function QuestionList() {
  const [q, setQ] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [tagIds, setTagIds] = useState<string[]>([]);
  const [due, setDue] = useState(false);
  const [companyIds, setCompanyIds] = useState<string[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [importError, setImportError] = useState("");
  const [importResult, setImportResult] = useState<QuestionImportResult | null>(null);
  const [companyId, setCompanyId] = useState("");
  const [newCompany, setNewCompany] = useState("");
  const queryClient = useQueryClient();
  const tags = useQuery({ queryKey: ["tags"], queryFn: () => api<Tag[]>("/api/tags") });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/api/companies") });
  const questions = useQuery({
    queryKey: ["questions", q, difficulty, tagIds, companyIds, due],
    queryFn: () => {
      const params = new URLSearchParams();
      if (q) params.set("q", q);
      if (difficulty) params.set("difficulty", difficulty);
      for (const id of tagIds) params.append("tag", id);
      for (const id of companyIds) params.append("company_id", id);
      if (due) params.set("due", "true");
      const query = params.toString();
      return api<Question[]>(`/api/questions${query ? `?${query}` : ""}`);
    },
  });
  const importCsv = useMutation({
    mutationFn: async (file: File) => {
      const selectedId = await resolveCompanyId(companyId, newCompany);
      const body = new FormData();
      body.append("file", file);
      if (selectedId) body.append("company_id", selectedId);
      return api<QuestionImportResult>("/api/questions/import", { method: "POST", body });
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

  function onImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = event.currentTarget.elements.namedItem("file");
    const file = input instanceof HTMLInputElement ? input.files?.[0] : undefined;
    if (!file) return;
    importCsv.mutate(file);
  }

  return (
    <section>
      <div className="page-head">
        <div>
          <p className="eyebrow">Problem set</p>
          <h1>Problems</h1>
          <p className="muted">
            {questions.data ? `${questions.data.length} in this view` : "Problems you have solved, tagged, and scheduled."}
          </p>
        </div>
        <div className="actions">
          <button type="button" className="ghost" onClick={() => setImportOpen((open) => !open)}>
            Import CSV
          </button>
          <Link className="primary button" to="/questions/new">
            Add question
          </Link>
        </div>
      </div>
      {importOpen ? (
        <form className="card form import-panel" onSubmit={onImport}>
          <p className="muted">
            Use columns title, url, and difficulty. tags, companies, and notes are optional. Separate several tags or
            companies with commas or semicolons. Extra columns such as frequency are ignored. A URL already in your
            bank is skipped. Pick a company to attach it to every problem in this file, including ones already in your
            bank. A typed name is used when both fields are filled.
          </p>
          <label>
            Company for these problems
            <select value={companyId} onChange={(event) => setCompanyId(event.target.value)}>
              <option value="">No company</option>
              {companies.data?.map((company) => (
                <option key={company.id} value={company.id}>
                  {company.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Or add a new company
            <input
              value={newCompany}
              placeholder="Company name"
              onChange={(event) => setNewCompany(event.target.value)}
            />
          </label>
          <input name="file" type="file" accept=".csv,text/csv" required />
          <div className="row">
            <button className="primary" type="submit" disabled={importCsv.isPending}>
              {importCsv.isPending ? "Importing…" : "Import"}
            </button>
          </div>
          {importError ? <p className="error">{importError}</p> : null}
          {importResult ? (
            <div>
              <p>
                Created {importResult.created}. Skipped {importResult.skipped}.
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
      <div className="filters">
        <input placeholder="Search title" value={q} onChange={(event) => setQ(event.target.value)} />
        <select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
          <option value="">All difficulties</option>
          <option value="easy">Easy</option>
          <option value="medium">Medium</option>
          <option value="hard">Hard</option>
        </select>
        <MultiFilter
          label="Tags"
          emptyLabel="All tags"
          items={tags.data ?? []}
          selected={tagIds}
          onChange={setTagIds}
        />
        <MultiFilter
          label="Companies"
          emptyLabel="All companies"
          items={companies.data ?? []}
          selected={companyIds}
          onChange={setCompanyIds}
        />
        <label className="check">
          <input type="checkbox" checked={due} onChange={(event) => setDue(event.target.checked)} />
          Due
        </label>
      </div>
      <div className="table-wrap">
        <table className="problems">
          <thead>
            <tr>
              <th>Status</th>
              <th>Title</th>
              <th>Difficulty</th>
              <th>Topics</th>
              <th>Companies</th>
              <th>Next review</th>
            </tr>
          </thead>
          <tbody>
            {questions.isLoading ? (
              <tr>
                <td colSpan={6} className="empty">
                  Loading problems…
                </td>
              </tr>
            ) : null}
            {questions.data?.length === 0 ? (
              <tr>
                <td colSpan={6} className="empty">
                  No problems yet. Add the first one you solved.
                </td>
              </tr>
            ) : null}
            {questions.data?.map((question) => (
              <tr key={question.id}>
                <td>
                  <span
                    className={
                      question.is_due ? "status due" : question.review_state ? "status solved" : "status"
                    }
                    title={question.is_due ? "Due for review" : question.review_state ? "Solved" : "Not reviewed"}
                  >
                    {question.is_due ? "!" : question.review_state ? "✓" : ""}
                  </span>
                </td>
                <td>
                  <Link className="title-link" to={`/questions/${question.id}`}>
                    {question.title}
                  </Link>
                </td>
                <td>
                  <span className={`diff ${question.difficulty}`}>{question.difficulty}</span>
                </td>
                <td>
                  <div className="topic-row">
                    {question.tags.length === 0 ? <span className="muted">—</span> : null}
                    {question.tags.slice(0, 3).map((item) => (
                      <span className="pill" key={item.id}>
                        {item.name}
                      </span>
                    ))}
                    {question.tags.length > 3 ? <span className="muted">+{question.tags.length - 3}</span> : null}
                  </div>
                </td>
                <td>
                  <div className="topic-row">
                    {question.companies.length === 0 ? <span className="muted">—</span> : null}
                    {question.companies.map((item) => (
                      <span className="pill" key={item.id}>
                        {item.name}
                      </span>
                    ))}
                  </div>
                </td>
                <td className="muted">{formatWhen(question.review_state?.due_at ?? null)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
