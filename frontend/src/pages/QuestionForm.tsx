import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { Company, Difficulty, Question, Tag } from "../api/types";

function NamePicker({
  label,
  items,
  selected,
  onChange,
  onCreate,
}: {
  label: string;
  items: { id: string; name: string }[];
  selected: string[];
  onChange: (ids: string[]) => void;
  onCreate: (name: string) => Promise<{ id: string }>;
}) {
  const [draft, setDraft] = useState("");

  async function commit() {
    const name = draft.trim();
    if (!name) return;
    const existing = items.find((item) => item.name.toLowerCase() === name.toLowerCase());
    const id = existing ? existing.id : (await onCreate(name)).id;
    if (!selected.includes(id)) onChange([...selected, id]);
    setDraft("");
  }

  return (
    <fieldset>
      <legend>{label}</legend>
      <div className="picker">
        <input
          value={draft}
          placeholder={`Add ${label.toLowerCase()}`}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              void commit();
            }
          }}
        />
        <button type="button" className="ghost" onClick={() => void commit()}>
          Add
        </button>
      </div>
      <div className="chips">
        {items.map((item) => {
          const active = selected.includes(item.id);
          return (
            <button
              type="button"
              key={item.id}
              className={active ? "chip active" : "chip"}
              onClick={() =>
                onChange(active ? selected.filter((id) => id !== item.id) : [...selected, item.id])
              }
            >
              {item.name}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function QuestionForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const existing = useQuery({
    queryKey: ["question", id],
    queryFn: () => api<Question>(`/api/questions/${id}`),
    enabled: Boolean(id),
  });
  const tags = useQuery({ queryKey: ["tags"], queryFn: () => api<Tag[]>("/api/tags") });
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/api/companies") });

  const question = existing.data;
  const [title, setTitle] = useState("");
  const [url, setUrl] = useState("");
  const [difficulty, setDifficulty] = useState<Difficulty>("medium");
  const [notes, setNotes] = useState("");
  const [tagIds, setTagIds] = useState<string[]>([]);
  const [companyIds, setCompanyIds] = useState<string[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!question) return;
    setTitle(question.title);
    setUrl(question.url);
    setDifficulty(question.difficulty);
    setNotes(question.notes ?? "");
    setTagIds(question.tags.map((tag) => tag.id));
    setCompanyIds(question.companies.map((company) => company.id));
  }, [question]);

  const save = useMutation({
    mutationFn: async () => {
      const body = {
        title,
        url,
        difficulty,
        notes: notes || null,
        tag_ids: tagIds,
        company_ids: companyIds,
      };
      if (id) {
        return api<Question>(`/api/questions/${id}`, { method: "PATCH", body: JSON.stringify(body) });
      }
      return api<Question>("/api/questions", { method: "POST", body: JSON.stringify(body) });
    },
    onSuccess: async (saved) => {
      await queryClient.invalidateQueries();
      navigate(`/questions/${saved.id}`);
    },
    onError: (err: Error) => setError(err.message),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <section>
      <p className="eyebrow">{id ? "Edit" : "New problem"}</p>
      <h1>{id ? "Edit question" : "Add question"}</h1>
      <form className="card form" onSubmit={onSubmit}>
        <label>
          Title
          <input value={title} onChange={(event) => setTitle(event.target.value)} required />
        </label>
        <label>
          LeetCode URL
          <input value={url} onChange={(event) => setUrl(event.target.value)} type="url" required />
        </label>
        <label>
          Difficulty
          <select value={difficulty} onChange={(event) => setDifficulty(event.target.value as Difficulty)}>
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </label>
        <label>
          Standing notes
          <textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={4} />
        </label>
        <NamePicker
          label="Tags"
          items={tags.data ?? []}
          selected={tagIds}
          onChange={setTagIds}
          onCreate={async (name) => {
            const created = await api<Tag>("/api/tags", { method: "POST", body: JSON.stringify({ name }) });
            await queryClient.invalidateQueries({ queryKey: ["tags"] });
            return created;
          }}
        />
        <NamePicker
          label="Companies"
          items={companies.data ?? []}
          selected={companyIds}
          onChange={setCompanyIds}
          onCreate={async (name) => {
            const created = await api<Company>("/api/companies", {
              method: "POST",
              body: JSON.stringify({ name }),
            });
            await queryClient.invalidateQueries({ queryKey: ["companies"] });
            return created;
          }}
        />
        {error ? <p className="error">{error}</p> : null}
        <div className="row">
          <button className="primary" type="submit" disabled={save.isPending}>
            Save
          </button>
          <Link className="ghost button" to={id ? `/questions/${id}` : "/questions"}>
            Cancel
          </Link>
        </div>
      </form>
    </section>
  );
}
