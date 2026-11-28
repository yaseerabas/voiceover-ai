/** Typed HTTP client for the VoiceOver AI backend. */
import type {
  CreateGenerationPayload,
  Generation,
  GenerationCreated,
  GenerationList,
  Voice,
} from "@/lib/api/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;

  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `Request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail: unknown = response.statusText;
    try {
      const body = await response.json();
      detail = (body as { detail?: unknown }).detail ?? body;
    } catch {
      // non-JSON error body
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  /** Kick off a new generation. Returns immediately; status via polling. */
  createGeneration(payload: CreateGenerationPayload): Promise<GenerationCreated> {
    return request<GenerationCreated>("/api/v1/generations", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  /** Get a generation by id, including chunks. */
  getGeneration(id: string): Promise<Generation> {
    return request<Generation>(`/api/v1/generations/${id}`);
  },

  /** List generations, newest first, paginated. */
  listGenerations(offset = 0, limit = 20): Promise<GenerationList> {
    return request<GenerationList>(
      `/api/v1/generations?offset=${offset}&limit=${limit}`,
    );
  },

  /** Download the merged audio for a completed generation. */
  async getGenerationAudio(id: string): Promise<Blob> {
    const response = await fetch(`${API_BASE_URL}/api/v1/generations/${id}/audio`);
    if (!response.ok) {
      throw new ApiError(response.status, response.statusText);
    }
    return response.blob();
  },

  /** Retry a failed generation. */
  retryGeneration(id: string): Promise<Generation> {
    return request<Generation>(`/api/v1/generations/${id}/retry`, {
      method: "POST",
    });
  },

  /** List available voices (system + cloned). */
  listVoices(): Promise<Voice[]> {
    return request<Voice[]>("/api/v1/voices?include_cloned=true");
  },
};
