import { Suspense } from "react";
import type { Metadata } from "next";
import { PageContainer } from "@/components/shared/page";
import { Skeleton } from "@/components/ui/skeleton";
import { PaperDetail } from "@/features/papers/paper-detail";

export const metadata: Metadata = { title: "Paper" };

async function Loader({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <PaperDetail id={id} />;
}

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return (
    <Suspense
      fallback={
        <PageContainer>
          <Skeleton className="h-8 w-2/3" />
        </PageContainer>
      }
    >
      <Loader params={params} />
    </Suspense>
  );
}
