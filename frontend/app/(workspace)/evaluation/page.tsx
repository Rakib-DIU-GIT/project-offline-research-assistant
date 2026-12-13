import type { Metadata } from "next";
import { EvaluationView } from "@/features/evaluation/evaluation-view";

export const metadata: Metadata = { title: "Evaluation" };

export default function Page() {
  return <EvaluationView />;
}
