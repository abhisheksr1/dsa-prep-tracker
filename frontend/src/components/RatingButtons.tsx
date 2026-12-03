import { FormEvent, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Question, Rating, ReviewState } from "../api/types";
import { nextIntervalDays, reminderText } from "../srs";

const RATINGS: { id: Rating; label: string }[] = [
  { id: "again", label: "Again" },
  { id: "hard", label: "Hard" },
  { id: "good", label: "Good" },
  { id: "easy", label: "Easy" },
];

export function RatingButtons({ questionId, review }: { questionId: string; review: ReviewState | null }) {
  const queryClient = useQueryClient();
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const reviewMutation = useMutation({
    mutationFn: (rating: Rating) =>
      api<Question>(`/api/questions/${questionId}/reviews`, {
        method: "POST",
        body: JSON.stringify({ rating, notes: notes || null }),
      }),
    onSuccess: async () => {
      setNotes("");
      setError("");
      await queryClient.invalidateQueries();
    },
    onError: (err: Error) => setError(err.message),
  });

  return (
    <form
      className="rating"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
      }}
    >
      <label>
        Notes for this attempt
        <textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={3} />
      </label>
      <div className="rating-row">
        {RATINGS.map((rating) => {
          const hint = reminderText(nextIntervalDays(review, rating.id));
          return (
            <button
              key={rating.id}
              type="button"
              className={`rate rate-${rating.id}`}
              title={hint}
              disabled={reviewMutation.isPending}
              onClick={() => reviewMutation.mutate(rating.id)}
            >
              {rating.label}
              <span className="tip">{hint}</span>
            </button>
          );
        })}
      </div>
      {error ? <p className="error">{error}</p> : null}
    </form>
  );
}
