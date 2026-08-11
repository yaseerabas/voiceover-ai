/** API types mirroring the FastAPI backend schemas. */

export type GenerationStatus =
  | "queued"
  | "analyzing"
  | "searching"
  | "scripting"
  | "validating"
  | "chunking"
  | "synthesizing"
  | "merging"
  | "completed"
  | "failed";

export type GenerationMode = "audio" | "script";

export type ChunkStatus = "pending" | "processing" | "completed" | "failed";

export type OutputFormat = "mp3" | "wav" | "flac" | "opus" | "pcm";

export interface CreateGenerationPayload {
  prompt: string;
  language?: string | null;
  duration?: string | null;
  voice?: string | null;
  creativity?: number;
  research_mode?: boolean;
  output_format?: OutputFormat;
  mode?: GenerationMode;
}

export interface Chunk {
  id: string;
  order: number;
  instruction: string;
  text: string;
  status: ChunkStatus;
  duration_ms: number | null;
}

export interface Generation {
  id: string;
  prompt: string;
  content_type: string | null;
  language: string | null;
  duration: string | null;
  voice_id: string | null;
  creativity: number;
  research_mode: boolean;
  output_format: OutputFormat;
  mode: GenerationMode;
  status: GenerationStatus;
  progress: number;
  error: string | null;
  title: string | null;
  estimated_duration: number | null;
  script_json: ScriptOutput | null;
  audio_url: string | null;
  created_at: string;
  updated_at: string;
  chunks: Chunk[];
}

export interface GenerationCreated {
  id: string;
  status: GenerationStatus;
  progress: number;
}

export interface GenerationList {
  items: Generation[];
  total: number;
}

export interface Voice {
  id: string;
  name: string;
  gender: string;
  use_cases: string[];
}

export interface ScriptSegment {
  id: number;
  speaker: string;
  instruction: string;
  text: string;
  pause_duration?: number | null;
  estimated_characters?: number | null;
}

export interface ScriptOutput {
  title: string;
  language: string;
  estimated_duration: number;
  segments: ScriptSegment[];
}
