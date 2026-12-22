export type Role = "owner" | "admin" | "member" | "reviewer";
export interface Business {
  name: string;
  business_type: string | null;
  industry: string | null;
  country: string;
  state: string | null;
  city: string | null;
  gstin: string | null;
  contact_email: string | null;
  contact_phone: string | null;
}
export interface Workspace extends Business {
  has_cases?: boolean;
  id: string;
  role: Role;
}
export interface Member {
  user_id: string;
  display_name: string | null;
  role: Role;
  active: boolean;
}
export const statuses = {
  draft: "Draft",
  open: "Open",
  processing: "In progress",
  awaiting_evidence: "Awaiting evidence",
  review: "Under review",
  resolved: "Resolved",
  archived: "Archived",
};
export const priorities = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};
export type Status = keyof typeof statuses;
export type Priority = keyof typeof priorities;
export interface CaseRecord {
  id: string;
  workspace_id: string;
  title: string;
  reference: string;
  buyer_name: string | null;
  buyer_details: string | null;
  supplier_name: string | null;
  description: string | null;
  transaction_type: string | null;
  disputed_amount: string | null;
  currency: string;
  invoice_reference: string | null;
  purchase_order_reference: string | null;
  transaction_date: string | null;
  status: Status;
  priority: Priority;
  updated_at: string;
  created_at: string;
}
export interface Evidence {
  id: string;
  case_id: string;
  original_name: string;
  media_type: string;
  size_bytes: number;
  sha256: string;
  created_at: string;
  document_type: string | null;
  uploaded_by: string;
  status: string;
}
export interface Activity {
  id: string;
  case_id: string | null;
  event_type: string;
  actor_id: string | null;
  occurred_at: string;
  payload: {
    status?: Status;
    priority?: Priority;
    role?: Role;
    active?: boolean;
  };
}
export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}
export interface Overview {
  metrics: {
    active: number;
    amounts: Record<string, string>;
    statuses: Partial<Record<Status, number>>;
    priorities: Partial<Record<Priority, number>>;
  };
  recent_cases: CaseRecord[];
  activity: Activity[];
}
