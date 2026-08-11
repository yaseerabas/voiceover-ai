"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { toast } from "@/lib/toast";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Spinner } from "@/components/ui/spinner";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { useCreateGeneration, useVoices } from "@/lib/hooks";
import type { GenerationMode, OutputFormat } from "@/lib/api";

const OUTPUT_FORMATS: { label: string; value: OutputFormat }[] = [
  { label: "MP3", value: "mp3" },
  { label: "WAV", value: "wav" },
  { label: "FLAC", value: "flac" },
  { label: "Opus", value: "opus" },
  { label: "PCM", value: "pcm" },
];

const MODES: { label: string; value: GenerationMode }[] = [
  { label: "Audio", value: "audio" },
  { label: "Script only", value: "script" },
];

const voiceItems = (voices: { id: string; name: string }[] | undefined) => [
  { label: "Default voice", value: null },
  ...(voices ?? []).map((voice) => ({ label: voice.name, value: voice.id })),
];

export function CreateGenerationForm() {
  const router = useRouter();
  const create = useCreateGeneration();
  const { data: voices } = useVoices();

  const [prompt, setPrompt] = useState("");
  const [voice, setVoice] = useState<string | null>(null);
  const [duration, setDuration] = useState("");
  const [language, setLanguage] = useState("");
  const [creativity, setCreativity] = useState(0.5);
  const [researchMode, setResearchMode] = useState(false);
  const [outputFormat, setOutputFormat] = useState<OutputFormat>("mp3");
  const [mode, setMode] = useState<GenerationMode>("audio");

  const items = useMemo(
    () =>
      voiceItems(
        [...(voices ?? [])].sort((a, b) => a.name.localeCompare(b.name)),
      ),
    [voices],
  );

  const canSubmit = prompt.trim().length >= 3 && !create.isPending;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const created = await create.mutateAsync({
        prompt: prompt.trim(),
        voice,
        duration: duration || null,
        language: language || null,
        creativity,
        research_mode: researchMode,
        output_format: outputFormat,
        mode,
      });
      toast.success("Generation started");
      router.push(`/generations/${created.id}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create generation");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Create a voice-over</CardTitle>
        <CardDescription>
          Describe what you want narrated, and we&apos;ll script, synthesize, and merge it.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="flex flex-col gap-6">
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="prompt">Prompt</FieldLabel>
              <Textarea
                id="prompt"
                rows={4}
                placeholder="Generate a professional 5-minute podcast introducing AI agents to software developers."
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                required
                minLength={3}
              />
              <FieldDescription>
                Be specific about topic, tone, and target audience for best results.
              </FieldDescription>
            </Field>
          </FieldGroup>

          <FieldGroup className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field>
              <FieldLabel>Voice</FieldLabel>
              <Select items={items} value={voice} onValueChange={(v) => setVoice(v as string | null)}>
                <SelectTrigger className="w-full">
                  <SelectValue placeholder="Default voice" />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {items.map((item) => (
                      <SelectItem key={item.value ?? "__default"} value={item.value ?? null}>
                        {item.label}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>

            <Field>
              <FieldLabel htmlFor="duration">Duration</FieldLabel>
              <Input
                id="duration"
                placeholder="e.g. 5 minutes"
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
              />
            </Field>

            <Field>
              <FieldLabel htmlFor="language">Language</FieldLabel>
              <Input
                id="language"
                placeholder="e.g. English"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              />
            </Field>

            <Field>
              <FieldLabel>Output format</FieldLabel>
              <Select
                items={OUTPUT_FORMATS}
                value={outputFormat}
                onValueChange={(v) => setOutputFormat(v as OutputFormat)}
              >
                <SelectTrigger className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {OUTPUT_FORMATS.map((format) => (
                      <SelectItem key={format.value} value={format.value}>
                        {format.label}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>

            <Field>
              <FieldLabel>Mode</FieldLabel>
              <Select items={MODES} value={mode} onValueChange={(v) => setMode(v as GenerationMode)}>
                <SelectTrigger className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {MODES.map((m) => (
                      <SelectItem key={m.value} value={m.value}>
                        {m.label}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>

            <Field>
              <FieldLabel htmlFor="creativity">Creativity: {creativity.toFixed(1)}</FieldLabel>
              <Slider
                id="creativity"
                min={0.2}
                max={1}
                step={0.2}
                value={creativity}
                onValueChange={(v) => setCreativity(Array.isArray(v) ? v[0] : v)}
              />
            </Field>
          </FieldGroup>

          <FieldGroup>
            <Field orientation="horizontal">
              <FieldLabel htmlFor="research">Research mode</FieldLabel>
              <Switch
                id="research"
                checked={researchMode}
                onCheckedChange={setResearchMode}
              />
              <FieldDescription>
                Adds web search context to the script (Tavily).
              </FieldDescription>
            </Field>
          </FieldGroup>

          <div className="flex justify-end">
            <Button type="submit" disabled={!canSubmit}>
              {create.isPending && <Spinner data-icon="inline-start" />}
              {create.isPending ? "Submitting…" : "Generate"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
