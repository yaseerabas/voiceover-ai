"use client";

import Link from "next/link";
import { useEffect } from "react";
import { ArrowLeftIcon, DownloadIcon, RefreshCcwIcon } from "lucide-react";
import { api } from "@/lib/api";
import { useGeneration, useRetryGeneration, useVoices } from "@/lib/hooks";
import { useGenerationStore } from "@/lib/store";
import type { Generation } from "@/lib/api";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { StatusBadge } from "./status-badge";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

function useVoiceName(id: string | null): string {
  const { data: voices } = useVoices();
  return voices?.find((v) => v.id === id)?.name ?? id ?? "Default";
}

function downloadAudio(id: string, format: string) {
  api.getGenerationAudio(id).then((blob) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `voiceover-${id}.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  });
}

function ScriptView({ generation }: { generation: Generation }) {
  const script = generation.script_json;
  if (!script) return <p className="text-sm text-muted-foreground">No script available.</p>;
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h3 className="font-medium">{script.title}</h3>
        <p className="text-sm text-muted-foreground">
          {script.language} · ~{script.estimated_duration}s
        </p>
      </div>
      <Separator />
      {script.segments.map((segment) => (
        <div key={segment.id} className="flex flex-col gap-1">
          <div className="flex items-baseline justify-between gap-3">
            <strong className="text-sm">{segment.speaker}</strong>
            {segment.instruction && (
              <span className="text-xs text-muted-foreground">{segment.instruction}</span>
            )}
          </div>
          <p className="text-sm leading-relaxed">{segment.text}</p>
        </div>
      ))}
    </div>
  );
}

function ChunkTable({ generation }: { generation: Generation }) {
  if (generation.chunks.length === 0) {
    return <p className="text-sm text-muted-foreground">No chunks yet.</p>;
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-12">#</TableHead>
          <TableHead>Text</TableHead>
          <TableHead className="w-32">Status</TableHead>
          <TableHead className="w-24">Duration</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {generation.chunks.map((chunk) => (
          <TableRow key={chunk.id}>
            <TableCell className="text-muted-foreground">{chunk.order + 1}</TableCell>
            <TableCell className="max-w-md truncate">{chunk.text}</TableCell>
            <TableCell>
              <Badge variant={chunk.status === "failed" ? "destructive" : chunk.status === "completed" ? "default" : "secondary"}>
                {chunk.status}
              </Badge>
            </TableCell>
            <TableCell className="text-muted-foreground">
              {chunk.duration_ms != null ? `${(chunk.duration_ms / 1000).toFixed(1)}s` : "—"}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function DetailSkeleton() {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <Skeleton className="h-9 w-28" />
        <Skeleton className="h-9 w-64" />
      </div>
      <Card>
        <CardContent className="flex flex-col gap-4">
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-2 w-full" />
        </CardContent>
      </Card>
      <Card>
        <CardContent>
          <Skeleton className="h-40 w-full" />
        </CardContent>
      </Card>
    </div>
  );
}

export function GenerationDetail({ id }: { id: string }) {
  const { data, isLoading, isError, refetch } = useGeneration(id);
  const retry = useRetryGeneration();
  const setCurrent = useGenerationStore((s) => s.setCurrent);
  const voiceName = useVoiceName(data?.voice_id ?? null);

  useEffect(() => {
    setCurrent(id);
    return () => setCurrent(null);
  }, [id, setCurrent]);

  if (isLoading) return <DetailSkeleton />;

  if (isError || !data) {
    return (
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-4">
        <Button variant="ghost" render={<Link href="/generations" />} nativeButton={false}>
          <ArrowLeftIcon data-icon="inline-start" />
          Back
        </Button>
        <Card>
          <CardContent className="flex flex-col items-center gap-4">
            <Alert variant="destructive" className="w-full">
              <AlertTitle>Could not load this generation</AlertTitle>
              <AlertDescription>It may have been deleted, or the backend is unreachable.</AlertDescription>
            </Alert>
            <Button variant="outline" onClick={() => refetch()}>
              <RefreshCcwIcon data-icon="inline-start" />
              Retry
            </Button>
          </CardContent>
        </Card>
      </main>
    );
  }

  const running = data.status !== "completed" && data.status !== "failed";
  const outputFormat = data.output_format;

  async function handleRetry() {
    await retry.mutateAsync(id);
  }

  function handleDownload() {
    api.getGenerationAudio(id).then(
      () => {},
      () => {},
    );
    downloadAudio(id, outputFormat);
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-4">
      <header className="flex items-center justify-between gap-3">
        <Button variant="ghost" render={<Link href="/generations" />} nativeButton={false}>
          <ArrowLeftIcon data-icon="inline-start" />
          Back
        </Button>
        <h1 className="min-w-0 flex-1 truncate text-center font-heading text-xl font-semibold tracking-tight">
          {data.title ?? "Generation"}
        </h1>
        <StatusBadge status={data.status} />
      </header>

      <Card>
        <CardHeader>
          <CardTitle>Overview</CardTitle>
          <CardDescription>{data.prompt}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-x-4 gap-y-2 text-sm text-muted-foreground">
            <span>Type: {data.content_type ?? "—"}</span>
            <span>Voice: {voiceName}</span>
            <span>Language: {data.language ?? "—"}</span>
            <span>Duration: {data.duration ?? "auto"}</span>
            <span>Format: {data.output_format}</span>
            <span>Mode: {data.mode}</span>
            <span>Research: {data.research_mode ? "on" : "off"}</span>
          </div>

          {running && (
            <div className="flex flex-col gap-1.5">
              <Progress value={data.progress} aria-label={`Progress: ${data.progress}%`} />
              <p className="text-xs text-muted-foreground">{data.progress}%</p>
            </div>
          )}

          {data.error && (
            <Alert variant="destructive">
              <AlertTitle>Generation failed</AlertTitle>
              <AlertDescription>{data.error}</AlertDescription>
            </Alert>
          )}

          <div className="flex flex-wrap items-center gap-3">
            {data.status === "completed" && data.audio_url && (
              <>
                <Button onClick={handleDownload}>
                  <DownloadIcon data-icon="inline-start" />
                  Download audio
                </Button>
                {data.audio_url.startsWith("/") && (
                  <audio controls src={`${API_BASE_URL}${data.audio_url}`} className="h-9" />
                )}
              </>
            )}
            {data.status === "failed" && (
              <Button variant="outline" onClick={handleRetry} disabled={retry.isPending}>
                {retry.isPending && <Spinner data-icon="inline-start" />}
                {retry.isPending ? "Retrying…" : "Retry"}
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <Tabs defaultValue="script">
            <TabsList>
              <TabsTrigger value="script">Script</TabsTrigger>
              <TabsTrigger value="chunks">Chunks ({data.chunks.length})</TabsTrigger>
            </TabsList>
            <TabsContent value="script" className="pt-4">
              <ScriptView generation={data} />
            </TabsContent>
            <TabsContent value="chunks" className="pt-4">
              <ChunkTable generation={data} />
            </TabsContent>
          </Tabs>
        </CardHeader>
      </Card>
    </main>
  );
}
