import type { Rating, ReviewState } from "./api/types";

const INITIAL_EASE = 2.5;
const MIN_EASE = 1.3;
const LEARNING_STEPS = [1, 7, 30];
const FIRST_HARD_DAYS = 3;
const FIRST_GOOD_DAYS = 7;
const FIRST_EASY_DAYS = 15;
const HARD_INTERVAL_FACTOR = 1.2;
const EASY_BONUS = 1.3;

function roundHalfEven(value: number): number {
  const floor = Math.floor(value);
  const fraction = value - floor;
  if (Math.abs(fraction - 0.5) < 1e-9) return floor % 2 === 0 ? floor : floor + 1;
  return Math.round(value);
}

function easeAfter(ease: number, rating: Rating): number {
  if (rating === "again") ease -= 0.2;
  else if (rating === "hard") ease -= 0.15;
  else if (rating === "easy") ease += 0.15;
  return Math.max(MIN_EASE, ease);
}

/** Days until the next email reminder if this rating is recorded now. Mirrors the backend scheduler. */
export function nextIntervalDays(state: ReviewState | null, rating: Rating): number {
  const ease0 = state?.ease ?? INITIAL_EASE;
  const interval0 = state?.interval_days ?? 0;
  const repetitions = state?.repetitions ?? 0;
  const ease = easeAfter(ease0, rating);

  if (rating === "again") return 1;

  if (repetitions < 3) {
    if (rating === "hard") return repetitions === 0 ? FIRST_HARD_DAYS : LEARNING_STEPS[repetitions - 1];
    if (rating === "good") return repetitions === 0 ? FIRST_GOOD_DAYS : LEARNING_STEPS[repetitions];
    if (repetitions === 0) return FIRST_EASY_DAYS;
    if (repetitions === 1) return 30;
    return Math.max(1, roundHalfEven(30 * ease * EASY_BONUS));
  }

  const previous = Math.max(interval0, 1);
  if (rating === "hard") return Math.max(1, roundHalfEven(previous * HARD_INTERVAL_FACTOR));
  if (rating === "good") return Math.max(1, roundHalfEven(previous * ease));
  return Math.max(1, roundHalfEven(previous * ease * EASY_BONUS));
}

export function reminderText(days: number): string {
  if (days === 1) return "Email reminder tomorrow";
  return `Email reminder in ${days} days`;
}
