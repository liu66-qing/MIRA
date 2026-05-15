import type {
  AnalyzeOptions,
  AnalyzeResponse,
  MirrorFeedbackRequest,
  MirrorFeedbackResponse,
  MirrorResultResponse,
  MirrorTraceResponse,
  ProfileResponse,
  Questionnaire,
  StyleProfileResponse,
} from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_MIRA_API_URL ?? "http://127.0.0.1:8000";

async function readApiError(response: Response): Promise<string> {
  const text = await response.text();
  if (!text) return `Request failed with ${response.status}`;
  try {
    const payload = JSON.parse(text) as {
      error?: { message?: string };
      detail?: string | { error?: { message?: string }; message?: string };
    };
    if (payload.error?.message) return payload.error.message;
    if (typeof payload.detail === "string") return payload.detail;
    if (payload.detail?.error?.message) return payload.detail.error.message;
    if (payload.detail?.message) return payload.detail.message;
    return text;
  } catch {
    return text;
  }
}

export async function startMirrorAnalysis(
  image: File,
  questionnaire: Questionnaire,
  options: AnalyzeOptions = {},
  userId?: string,
): Promise<AnalyzeResponse> {
  const body = new FormData();
  body.append("image", image);
  if (userId) body.append("user_id", userId);
  body.append(
    "user_preferences",
    JSON.stringify({
      ...questionnaire,
      creator_platforms: ["xiaohongshu", "douyin", "youtube"],
    }),
  );
  body.append(
    "options",
    JSON.stringify({
      analysis_goal: "full_style_analysis",
      include_agent_trace: true,
      use_memory: true,
      max_creator_matches: 5,
      ...options,
    }),
  );

  const response = await fetch(`${API_URL}/api/analyze`, {
    method: "POST",
    body,
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function getMirrorResult(taskId: string): Promise<MirrorResultResponse> {
  const response = await fetch(`${API_URL}/api/result/${taskId}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function getMirrorTrace(taskId: string): Promise<MirrorTraceResponse> {
  const response = await fetch(`${API_URL}/api/trace/${taskId}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function submitMirrorFeedback(payload: MirrorFeedbackRequest): Promise<MirrorFeedbackResponse> {
  const response = await fetch(`${API_URL}/api/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function createStyleProfile(image: File, questionnaire: Questionnaire): Promise<StyleProfileResponse> {
  const body = new FormData();
  body.append("image", image);
  body.append("questionnaire", JSON.stringify(questionnaire));

  const response = await fetch(`${API_URL}/api/v1/style-profile`, {
    method: "POST",
    body,
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function submitFeedback(sessionId: string, rating: number, signal: string, comment: string) {
  const response = await fetch(`${API_URL}/api/v1/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      rating,
      signal,
      comment,
    }),
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}

export async function getProfile(userId: string): Promise<ProfileResponse> {
  const response = await fetch(`${API_URL}/api/profile/${encodeURIComponent(userId)}`, {
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(await readApiError(response));
  }

  return response.json();
}
