import type { Metadata } from "next";
import { ComparisonView } from "@/features/comparison/comparison-view";

export const metadata: Metadata = { title: "Paper Comparison" };

export default function Page() {
  return <ComparisonView />;
}
