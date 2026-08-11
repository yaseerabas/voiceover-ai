import { CreateGenerationForm } from "@/components/generations/create-generation-form";

export default function HomePage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6">
      <CreateGenerationForm />
    </main>
  );
}
