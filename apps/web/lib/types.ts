export type SkinType = "dry" | "oily" | "combination" | "sensitive" | "normal";
export type Scenario = "daily_work" | "interview" | "date" | "travel" | "formal" | "school" | "other";

export type Questionnaire = {
  age_range: "18-24" | "25-30" | "31-40" | "40+" | "unknown";
  skin_type: SkinType;
  budget_min: number;
  budget_max: number;
  scenario: Scenario;
  style_goal: string;
  avoid: string[];
  makeup_experience: "beginner" | "intermediate" | "advanced";
  hair_preference: string;
  color_preference: string;
};

export type AnalyzeOptions = {
  analysis_goal?: "creator_match_only" | "outfit_only" | "beauty_only" | "full_style_analysis";
  include_agent_trace?: boolean;
  use_memory?: boolean;
  max_creator_matches?: number;
};

export type AnalyzeResponse = {
  task_id: string;
  status: "queued" | "running" | "completed" | "partial" | "failed" | "expired";
  created_at: string;
  estimated_seconds: number;
  next_poll_after_ms: number;
  links: {
    result?: string;
    trace?: string;
  };
  orchestrator_preview?: {
    analysis_goal?: string;
    selected_agents?: string[];
    reason?: string;
  };
};

export type MirrorCreatorMatch = {
  creator_id: string;
  name: string;
  platform: string;
  confidence: number;
  match_type?: string | null;
  final_score: number;
  face_similarity: number;
  style_similarity: number;
  content_tag_similarity: number;
  feedback_score: number;
  match_reasons: string[];
  reference_directions: string[];
  representative_videos: RepresentativeVideo[];
  do_not_copy: string[];
};

export type RepresentativeVideo = {
  video_id: string;
  title: string;
  thumbnail_url: string;
  platform?: string | null;
};

export type BeautyStep = {
  order: number;
  instruction: string;
  tip?: string | null;
};

export type BeautyPlaybook = {
  title: string;
  based_on_creator_ids: string[];
  why_this_route: string;
  skill_level: string;
  steps: BeautyStep[];
  product_suggestions: Array<{
    product_id: string;
    category: string;
    name: string;
    price_cny: number;
    why_fit: string;
    risk_note?: string | null;
  }>;
};

export type MirrorResult = {
  style_verdict?: {
    main_style: string;
    secondary_style?: string | null;
    keywords: string[];
    confidence: number;
    summary?: string | null;
  } | null;
  creator_matches: MirrorCreatorMatch[];
  outfit_blueprint?: {
    colors: string[];
    silhouette: string[];
    materials: string[];
    avoid: string[];
  } | null;
  beauty_playbooks: BeautyPlaybook[];
  representative_videos: RepresentativeVideo[];
  product_recommendations: Array<{
    product_id: string;
    category: string;
    name: string;
    price_cny: number;
    why_fit: string;
    risk_note?: string | null;
  }>;
  safety_warnings: string[];
  memory_summary: {
    used_memory: boolean;
    applied_preferences: string[];
  };
};

export type ProductRecommendation = MirrorResult["product_recommendations"][number];

export type MirrorResultResponse = {
  task_id: string;
  status: AnalyzeResponse["status"];
  profile_id?: string | null;
  completed_at?: string | null;
  current_agent?: string | null;
  progress?: {
    completed: number;
    total: number;
    message: string;
  } | null;
  next_poll_after_ms: number;
  result?: MirrorResult | null;
  degraded_reason?: string | null;
  degraded_agents?: string[];
  links: {
    trace?: string;
    profile?: string;
  };
};

export type MirrorTraceResponse = {
  task_id: string;
  status: string;
  started_at?: string | null;
  completed_at?: string | null;
  orchestrator_plan?: Record<string, unknown> | null;
  steps: Array<{
    step_id: string;
    agent: string;
    status: "pending" | "running" | "completed" | "degraded" | "corrected" | "skipped" | "failed";
    started_at?: string | null;
    completed_at?: string | null;
    duration_ms?: number | null;
    summary: string;
    tool_calls: Array<{
      tool_name: string;
      status: string;
      duration_ms?: number | null;
      input_summary?: string | null;
      output_summary?: string | null;
    }>;
    warnings: string[];
    error?: string | null;
  }>;
  critic_corrections: Array<{
    target: string;
    before_summary: string;
    after_summary: string;
    reason: string;
  }>;
  memory_updates: Array<{
    memory_type: string;
    target: string;
    weight_delta: number;
    source: string;
  }>;
};

export type FeedbackTargetType = "creator" | "style" | "beauty_playbook" | "product" | "outfit" | "overall";

export type FeedbackEventType =
  | "like"
  | "dislike"
  | "save"
  | "too_expensive"
  | "wrong_skin_type"
  | "too_sweet"
  | "more_daily"
  | "not_me"
  | "other";

export type MirrorFeedbackRequest = {
  user_id?: string;
  task_id: string;
  profile_id?: string | null;
  target_type: FeedbackTargetType;
  target_id?: string;
  event_type: FeedbackEventType;
  reason?: string;
  metadata?: Record<string, unknown>;
};

export type MirrorFeedbackResponse = {
  feedback_id: string;
  task_id: string;
  created_at: string;
  memory_update?: {
    applied: boolean;
    memory_type?: string | null;
    target?: string | null;
    weight_delta: number;
    message?: string | null;
  } | null;
};

export type ProfileMemory = {
  liked_styles: string[];
  disliked_styles: string[];
  liked_creators: string[];
  budget_limit_cny?: number | null;
  scene_priority: string[];
  skin_type?: string | null;
};

export type ProfileFavorites = {
  creators: string[];
  outfits: string[];
  products: string[];
};

export type ProfileHistoryEntry = {
  task_id: string;
  profile_id: string;
  created_at: string;
  summary?: string | null;
};

export type ProfileSnapshot = {
  profile_id: string;
  task_id: string;
  created_at: string;
  style_verdict?: {
    main_style: string;
    secondary_style?: string | null;
    keywords: string[];
    confidence: number;
    summary?: string | null;
  } | null;
};

export type ProfileResponse = {
  user_id: string;
  current_profile?: ProfileSnapshot | null;
  memory: ProfileMemory;
  favorites: ProfileFavorites;
  history: ProfileHistoryEntry[];
};

export type TraceEvent = {
  agent: string;
  status: "ok" | "failed";
  message: string;
  owned_key: string;
  at: string;
};

export type StyleProfileResponse = {
  session_id: string;
  image_asset: {
    filename: string;
    storage_key: string;
    delete_after: string;
  };
  image_signals: {
    contrast_level: "low" | "medium" | "high";
    feature_balance_notes: string[];
    safety_notice: string;
  };
  profile: {
    summary: string;
    aesthetic_coordinates: Record<string, string>;
    makeup_logic: string[];
    reference_paths: Array<{
      title: string;
      why_it_fits: string;
      execution_steps: string[];
      citations: string[];
    }>;
    product_map: Array<{
      id: string;
      name: string;
      category: string;
      price_cny: number;
      reason: string;
    }>;
    avoid_list: string[];
    skincare_safety_note: string;
  };
  trace: TraceEvent[];
};
