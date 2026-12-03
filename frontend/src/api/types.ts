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

export interface RoadmapSchedule {
  started_on: string | null;
  duration_days: number | null;
  revision_count: number;
  revision_days: number[];
  ends_on: string | null;
}

export interface Roadmap {
  company_id: string;
  schedule: RoadmapSchedule;
  items: {
    position: number;
    question: {
      id: string;
      title: string;
      url: string;
      difficulty: Difficulty;
      due_at: string | null;
      is_due: boolean;
      step: string | null;
    };
  }[];
}

export interface RoadmapImportResult {
  created: number;
  added: number;
  skipped: number;
  errors: ImportRowError[];
  roadmap: Roadmap;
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

export interface ImportRowError {
  row: number;
  message: string;
}

export interface QuestionImportResult {
  created: number;
  skipped: number;
  errors: ImportRowError[];
}

export interface TagMastery {
  tag_id: string;
  name: string;
  total: number;
  learning: number;
  mastered: number;
  score: number;
}
