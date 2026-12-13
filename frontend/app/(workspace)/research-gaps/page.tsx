import type { Metadata } from "next";
import { ResearchGapsView } from "@/features/research-gaps/research-gaps-view";

export const metadata: Metadata = { title: "Research Gaps" };

export default function Page() {
  return <ResearchGapsView />;
}
