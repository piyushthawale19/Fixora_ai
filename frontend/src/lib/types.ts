export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  active: boolean;
  created_at: string;
}

export interface Technician {
  id: number;
  name: string;
  phone_masked: string;
  service_area: string;
  supported_appliances: string[];
  active: boolean;
  assigned_count: number;
  available_slots: string[];
}

export interface Visit {
  id: number;
  customer_id: number;
  customer_name: string;
  customer_phone_masked: string;
  customer_language: string;
  customer_do_not_call: boolean;
  service_area: string;
  appliance: string;
  problem: string;
  address_landmark: string;
  service_date: string;
  slot_id: string;
  status: string;
  assigned_technician_id: number | null;
  assigned_technician_name: string | null;
  call_attempts: number;
  last_call_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CallResponse {
  id: number;
  visit_id: number;
  customer_id: number;
  customer_name: string;
  customer_phone_masked: string;
  appliance: string;
  service_date: string;
  slot_id: string;
  response_type: string;
  keypad_input: string | null;
  response_text: string | null;
  call_status: string;
  agent_decision: string | null;
  decision_reason: string | null;
  handoff_required: boolean;
  mongo_transcript_id: string | null;
  created_at: string;
}

export interface CallDetail {
  call: CallResponse;
  transcript: Record<string, unknown> | null;
  extracted_details: Record<string, unknown> | null;
  decision_log: Record<string, unknown> | null;
}

export interface ScheduleSlot {
  slot_id: string;
  technician_id: number;
  technician_name: string;
  service_area: string;
  service_date: string;
  is_booked: boolean;
  visit_id: number | null;
  customer_name: string | null;
  appliance: string | null;
  address_landmark: string | null;
  visit_status: string | null;
}

export interface WaitingListItem {
  id: number;
  customer_id: number;
  customer_name: string;
  customer_phone_masked: string;
  appliance: string;
  service_area: string;
  preferred_date: string;
  preferred_slot: string;
  priority: string;
  status: string;
  allocated_visit_id: number | null;
  created_at: string;
}

export interface HumanHandoff {
  id: number;
  visit_id: number;
  customer_id: number;
  customer_name: string;
  appliance: string;
  slot_id: string;
  service_date: string;
  thread_id: string | null;
  priority: string;
  reason: string;
  safety_alert: boolean;
  status: string;
  resolution_notes: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface KnowledgeDoc {
  id: number;
  title: string;
  category: "faq" | "price_list";
  content: string;
  is_demo_only: boolean;
  created_at: string;
  updated_at: string;
}

export interface RagQueryResult {
  question: string;
  answered: boolean;
  answer: string;
  confidence: number;
  escalate_to_human: boolean;
  escalation_reason: string | null;
  sources: Array<{
    doc_id: number;
    title: string;
    category: string;
    score: number;
    excerpt: string;
    is_demo_only: boolean;
  }>;
}

export interface DashboardSummary {
  service_date: string;
  timezone: string;
  total_visits: number;
  confirmed_visits: number;
  pending_confirmations: number;
  cancellation_requests: number;
  rescheduling_requests: number;
  no_answer_calls: number;
  available_technicians: number;
  waiting_list_customers: number;
  urgent_cases: number;
  human_handoffs: number;
  status_distribution: Array<{ status: string; count: number }>;
  technician_summary: Technician[];
  recent_calls: CallResponse[];
  alerts: Array<{
    id: number;
    visit_id: number;
    severity: string;
    title: string;
    message: string;
    created_at: string;
  }>;
}

export interface AgentWorkflowResult {
  thread_id: string;
  visit_id: number;
  call_response_id: number | null;
  handoff_id: number | null;
  calling_outcome: string;
  agent_reply: string;
  extracted_details: {
    appliance: string;
    problem: string;
    address_landmark: string | null;
    preferred_date: string;
    preferred_time_slot: string | null;
    language: string;
    is_clear: boolean;
    urgency: string;
    missing_fields: string[];
    human_handoff_required: boolean;
    intent: string;
  } | null;
  rag_result: RagQueryResult | null;
  decision: {
    decision: string;
    reason: string;
    priority: string;
    human_handoff_required: boolean;
    recommended_slots?: string[];
    allocated_waiting_list_id?: number | null;
  };
  execution_trace: Array<Record<string, unknown>>;
  interrupted_for_human: boolean;
  langsmith_enabled: boolean;
}

export interface AppSettings {
  business_name: string;
  operating_hours: string;
  timezone: string;
  service_date: string;
  fixed_demo_date: string | null;
  default_language: string;
  notifications_enabled: boolean;
  llm_provider: string;
  llm_mode_description: string;
  langsmith_enabled: boolean;
  langsmith_project: string;
  mongo_mode: string;
  admin_name: string;
  admin_email: string;
}

export interface TestCaseResult {
  id: string;
  title: string;
  expected: string;
  actual: string;
  decision_reason: string;
  status: "PASS" | "FAIL";
}

