"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const generationKeys = {
  all: ["generations"] as const,
  detail: (id: string) => ["generations", id] as const,
  list: (offset = 0, limit = 20) => ["generations", "list", offset, limit] as const,
};

export const voiceKeys = {
  all: ["voices"] as const,
};

/** Poll a generation by id; refetches faster while it is still running. */
export function useGeneration(id: string | null) {
  return useQuery({
    queryKey: generationKeys.detail(id ?? ""),
    queryFn: () => api.getGeneration(id as string),
    enabled: !!id,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      if (!status || status === "completed" || status === "failed") return false;
      return 2000;
    },
  });
}

export function useGenerations(offset = 0, limit = 20) {
  return useQuery({
    queryKey: generationKeys.list(offset, limit),
    queryFn: () => api.listGenerations(offset, limit),
    placeholderData: (prev) => prev,
  });
}

export function useVoices() {
  return useQuery({
    queryKey: voiceKeys.all,
    queryFn: () => api.listVoices(),
    staleTime: 5 * 60 * 1000,
  });
}

export function useCreateGeneration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.createGeneration,
    onSuccess: (created) => {
      queryClient.setQueryData(generationKeys.detail(created.id), {
        ...created,
        prompt: "",
        content_type: null,
        language: null,
        duration: null,
        voice_id: null,
        creativity: 0.5,
        research_mode: false,
        output_format: "mp3",
        mode: "audio",
        error: null,
        title: null,
        estimated_duration: null,
        script_json: null,
        audio_url: null,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        chunks: [],
      } satisfies import("@/lib/api").Generation);
      queryClient.invalidateQueries({ queryKey: generationKeys.all });
    },
  });
}

export function useRetryGeneration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.retryGeneration,
    onSuccess: (gen) => {
      queryClient.setQueryData(generationKeys.detail(gen.id), gen);
      queryClient.invalidateQueries({ queryKey: generationKeys.all });
    },
  });
}
