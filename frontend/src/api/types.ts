export type Difficulty = "easy" | "medium" | "hard";
export type Rating = "again" | "hard" | "good" | "easy";

export interface User {
  id: string;
  email: string;
  timezone: string;
  digest_hour: number;
}

export interface Tag {
  id: string;
  name: string;
}

export interface Company {
  id: string;
  name: string;
}

export interface ReviewState {
  ease: number;
  interval_days: number;
  repetitions: number;
  lapses: number;
  due_at: string | null;
  last_reviewed_at: string | null;
}

export interface ReviewLog {
  id: string;
  rating: Rating;
  notes: string | null;
  reviewed_at: string;
  ease_before: number;
  ease_after: number;
  interval_before: number;
  interval_after: number;
  repetitions_after: number;
}

export interface Question {
  id: string;
  title: string;
  url: string;
  difficulty: Difficulty;
  notes: string | null;
  created_at: string;
  updated_at: string;
  tags: Tag[];
  companies: Company[];
  review_state: ReviewState | null;
  is_due: boolean;
  recent_logs: ReviewLog[];
}

export interface Roadmap {
  company_id: string;
  items: { position: number; question: { id: string; title: string; url: string; difficulty: Difficulty; due_at: string | null; is_due: boolean } }[];
}

export interface Summary {
  solved_count: number;
  due_today: number;
  current_streak: number;
  longest_streak: number;
}

export interface HeatCell {
  date: string;
  count: number;
}

export interface TagMastery {
  tag_id: string;
  name: string;
  total: number;
  learning: number;
  mastered: number;
  score: number;
}
