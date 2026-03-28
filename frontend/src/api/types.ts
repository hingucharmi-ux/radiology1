export type User = {
  id: string;
  email: string;
  name: string;
  role: string;
};

export type AuthResponse = {
  user: User;
  access_token: string;
  refresh_token: string;
  token_type: string;
};

export type TemplateField = { name: string; type: string; required?: boolean };

export type Template = {
  id: string;
  name: string;
  structure: TemplateField[] | Record<string, unknown>;
  created_by: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type Report = {
  id: string;
  user_id: string;
  template_id: string;
  title: string;
  content: Record<string, unknown>;
  raw_transcription: string | null;
  audio_file_url: string | null;
  impression: string | null;
  status: string;
  created_at: string;
  updated_at: string;
};

export type ReportListResponse = {
  items: Report[];
  total: number;
  page: number;
  page_size: number;
};
