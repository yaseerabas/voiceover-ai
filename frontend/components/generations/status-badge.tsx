import { Badge } from "@/components/ui/badge";
import type { GenerationStatus } from "@/lib/api";

const STATUS_VARIANTS: Record<GenerationStatus, "default" | "secondary" | "destructive" | "outline" | "ghost"> = {
  queued: "secondary",
  analyzing: "secondary",
  searching: "secondary",
  scripting: "secondary",
  validating: "secondary",
  chunking: "secondary",
  synthesizing: "secondary",
  merging: "secondary",
  completed: "default",
  failed: "destructive",
};

export function StatusBadge({ status }: { status: GenerationStatus }) {
  return <Badge variant={STATUS_VARIANTS[status]}>{status}</Badge>;
}
