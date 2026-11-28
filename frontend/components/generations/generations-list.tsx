"use client";

import Link from "next/link";
import { FolderOpenIcon, HistoryIcon, RefreshCcwIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useGenerations } from "@/lib/hooks";
import type { Generation } from "@/lib/api";
import { StatusBadge } from "./status-badge";

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString();
}

function GenerationCard({ generation }: { generation: Generation }) {
  const running = generation.status !== "completed" && generation.status !== "failed";
  const title = generation.title ?? generation.prompt.slice(0, 60);
  const meta = `${generation.content_type ?? "—"} · ${generation.voice_id ?? "default voice"}`;

  return (
    <Card className="px-4">
      <Link href={`/generations/${generation.id}`} className="flex min-w-0 flex-col gap-1.5">
        <div className="flex min-w-0 items-center justify-between gap-3">
          <strong className="min-w-0 flex-1 truncate" title={title}>
            {title}
          </strong>
          <span className="shrink-0">
            <StatusBadge status={generation.status} />
          </span>
        </div>
        <div className="flex min-w-0 items-center justify-between gap-3 text-sm text-muted-foreground">
          <span className="min-w-0 truncate" title={meta}>
            {meta}
          </span>
          <span className="shrink-0 tabular-nums">{formatDate(generation.created_at)}</span>
        </div>
      </Link>
      {running && (
        <Progress value={generation.progress} aria-label={`Progress: ${generation.progress}%`} />
      )}
    </Card>
  );
}

function ListSkeleton() {
  return (
    <div className="flex flex-col gap-3">
      {Array.from({ length: 5 }).map((_, i) => (
        <Card key={i} className="flex flex-col gap-3 px-4">
          <Skeleton className="h-5 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
        </Card>
      ))}
    </div>
  );
}

export function GenerationsList() {
  const { data, isLoading, isError, refetch } = useGenerations();

  if (isLoading) return <ListSkeleton />;

  if (isError || !data) {
    return (
      <Card className="flex flex-col items-center gap-4 p-8 text-center">
        <p className="text-sm text-destructive">Failed to load generations. Is the backend running?</p>
        <Button variant="outline" onClick={() => refetch()}>
          <RefreshCcwIcon data-icon="inline-start" />
          Retry
        </Button>
      </Card>
    );
  }

  if (data.total === 0) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <HistoryIcon />
          </EmptyMedia>
          <EmptyTitle>No generations yet</EmptyTitle>
          <EmptyDescription>
            Your generated voice-overs will appear here. Start by creating one from the home page.
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent>
          <Button render={<Link href="/" />} nativeButton={false}>
            <FolderOpenIcon data-icon="inline-start" />
            New Generation
          </Button>
        </EmptyContent>
      </Empty>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {data.items.map((generation) => (
        <GenerationCard key={generation.id} generation={generation} />
      ))}
      {data.total > data.items.length && (
        <p className="text-sm text-muted-foreground">
          Showing {data.items.length} of {data.total} — pagination coming in a later phase.
        </p>
      )}
    </div>
  );
}
