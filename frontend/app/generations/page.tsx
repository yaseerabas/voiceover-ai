import Link from "next/link";
import { PlusIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GenerationsList } from "@/components/generations/generations-list";

export default function GenerationsPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6">
      <header className="flex items-center justify-between">
        <h1 className="font-heading text-2xl font-semibold tracking-tight">Generation History</h1>
        <Button render={<Link href="/" />} nativeButton={false}>
          <PlusIcon data-icon="inline-start" />
          New Generation
        </Button>
      </header>
      <GenerationsList />
    </main>
  );
}
