import { FormEvent, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Question, Rating } from "../api/types";

const RATINGS: { id: Rating; label: string }[] = [
  { id: "again", label: "Again" },
  { id: "hard", label: "Hard" },
  { id: "good", label: "Good" },
  { id: "easy", label: "Easy" },
];

export function RatingButtons({ questionId }: { questionId: string }) {
  const queryClient = useQueryClient();
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const review = useMutation({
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
        {RATINGS.map((rating) => (
          <button
            key={rating.id}
            type="button"
            className={rating.id === "good" ? "primary" : "ghost"}
            disabled={review.isPending}
            onClick={() => review.mutate(rating.id)}
          >
            {rating.label}
          </button>
        ))}
      </div>
      {error ? <p className="error">{error}</p> : null}
    </form>
  );
}
