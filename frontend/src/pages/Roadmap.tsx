import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Company, Question, Roadmap } from "../api/types";

export function RoadmapPage() {
  const queryClient = useQueryClient();
  const [companyId, setCompanyId] = useState("");
  const [addId, setAddId] = useState("");
  const companies = useQuery({ queryKey: ["companies"], queryFn: () => api<Company[]>("/api/companies") });
  const questions = useQuery({ queryKey: ["questions", "all"], queryFn: () => api<Question[]>("/api/questions") });
  const roadmap = useQuery({
    queryKey: ["roadmap", companyId],
    queryFn: () => api<Roadmap>(`/api/companies/${companyId}/roadmap`),
    enabled: Boolean(companyId),
  });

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

  const ids = roadmap.data?.items.map((item) => item.question.id) ?? [];

  function move(index: number, direction: -1 | 1) {
    const next = [...ids];
    const target = index + direction;
    if (target < 0 || target >= next.length) return;
    const [item] = next.splice(index, 1);
    next.splice(target, 0, item);
    save.mutate(next);
  }

  return (
    <section>
      <h1>Company roadmaps</h1>
      <p className="muted">An ordered path for each company. Order is saved as you move items.</p>
      <label>
        Company
        <select
          value={companyId}
          onChange={(event) => {
            setCompanyId(event.target.value);
            setAddId("");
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
          <ol className="list ordered">
            {roadmap.data?.items.map((item, index) => (
              <li key={item.question.id}>
                <span>
                  {index + 1}. {item.question.title}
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
