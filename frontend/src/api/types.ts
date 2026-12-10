export type Role = "startup" | "investor" | "staff";

export interface User {
  id: string;
  email: string;
  role: Role;
  is_verified?: boolean;
  preferred_language?: string;
}

/** One list value. `code` is what is stored and sent to the API; `name` is a fallback label. */
export interface Option {
  code: string;
  name: string;
}

export interface Dictionaries {
  sectors: Option[];
  stages: Option[];
  business_models: Option[];
  countries: Option[];
  investor_types: Option[];
  decline_reasons: { code: string; name: string }[];
  growth_periods: Option[];
}

export interface Deck {
  id: number | null;
  file_name: string;
  size: number;
  status: string;
  uploaded_at: string;
  processing_status?: string; 
  keep_original?: boolean;
  available?: boolean;
}

export interface Profile {
  company_name: string;
  sector: string; // "" = not chosen yet
  stage: string;
  business_model: string;
  country: string | null;
  amount_sought: string | null;
  mrr: string | null;
  growth_percent: string | null;
  growth_period: "" | "mom" | "yoy";
  team_size: number | null;
  status: "DRAFT" | "LIVE" | "PAUSED" | "REMOVED";
  deck: Deck | null;
  deck_max_mb: number;
  is_complete: boolean;
  missing_fields: string[];
}

export interface InvestorProfile {
  organization_name: string;
  investor_type: string | null;
  country: string;         // code
  contact_person_name: string;
  contact_email: string;
}
export type InvestorProfileInput = InvestorProfile;

export interface Mandate {
  version: number;
  is_current: boolean;
  sector_codes: string[];
  stage_codes: string[];
  country_codes: string[];
  business_model_codes: string[];
  check_min_eur: string;
  check_max_eur: string;
  source: string;
  created_at: string;
}

export interface MandateInput {
  sector_codes: string[];
  stage_codes: string[];
  country_codes: string[];
  business_model_codes: string[];
  check_min_eur: string;
  check_max_eur: string;
}

export interface InvestorState {
  status_confirmed: boolean;
  status_confirmed_at: string | null;
  mandate: Mandate | null;
  profile: InvestorProfile | null;
}

export interface LegalDocItem {
  code: string;
  version: number;
  title: string;
  body: string;
  language: string;
}

export interface DigestCardDto {
  id: string; // public_id знайомства (Introduction)
  card_id: number;
  position: number;
  sector: string;
  stage: string;
  country: string;
  target_amount: number;
  mrr?: number;
  team_size?: number;
  headline: string;
  problem_solution: string;
  team_summary: string;
  match_reasons: string[]; // ['sector', 'stage', 'country', 'check_size', 'business_model']
  action: "none" | "interested" | "declined";
}

export interface MandateHistoryDto {
  version: number;
  is_current: boolean;
  created_at: string;
  check_min_eur: string;
  check_max_eur: string;
  sector_codes: string[];
  stage_codes: string[];
  country_codes: string[];
  business_model_codes: string[];
}

export interface ReportPayload {
  reason_category: string;
  explanation: string;
  reporter_name: string;
  reporter_email: string;
  declaration_good_faith: boolean;
}

export interface StartupIntroDto {
  id: string; // public_id запиту знайомства
  investor_name: string;
  investor_type: string | null;
  message: string;
  interested_at: string;
  expires_at: string;
}

export type FeedCardDto = {
  id: string; sector: string; stage: string; country: string;
  target_amount: number; mrr: number | null; team_size: number | null;
  headline: string; problem_solution: string; team_summary: string;
  match_reasons: string[]; is_new: boolean; in_digest: boolean; went_live_at: string | null;
};

export type FeedPageDto = { items: FeedCardDto[];
                            digest_enabled: boolean;
                            next_cursor: string | null;
                            has_mandate: boolean };

export type FeedFilters = { sector: string[];
  stage: string[]; country: string[]; onlyNew: boolean; onlyDigest: boolean };

export type FeedRespondInput = { action: "interested" | "declined";
  investor_message?: string; decline_reason?: string };
