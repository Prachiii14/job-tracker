export const STATUSES = ["wishlist", "applied", "interview", "offer", "rejected"] as const;
export type Status = (typeof STATUSES)[number];

export const STATUS_LABELS: Record<Status, string> = {
  wishlist: "Wishlist",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
};

export type ReminderState = "overdue" | "today" | "upcoming";

export interface User {
  id: number;
  name: string;
  email: string;
}

export interface Application {
  id: number;
  company: string;
  role: string;
  status: Status;
  position: number;
  location: string | null;
  job_url: string | null;
  salary: string | null;
  job_description: string | null;
  notes: string | null;
  applied_date: string | null;
  reminder_date: string | null;
  reminder_note: string | null;
  reminder_state: ReminderState | null;
  created_at: string;
  updated_at: string;
}

export interface ApplicationInput {
  company: string;
  role: string;
  status?: Status;
  location: string | null;
  job_url: string | null;
  salary: string | null;
  job_description: string | null;
  notes: string | null;
  applied_date: string | null;
  reminder_date: string | null;
  reminder_note: string | null;
}

export interface Stats {
  total: number;
  active: number;
  by_status: Record<Status, number>;
  funnel: { applied: number; interview: number; offer: number };
  interview_rate: number | null;
  offer_rate: number | null;
  weekly_applications: { week_start: string; count: number }[];
}
