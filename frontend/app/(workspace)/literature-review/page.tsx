import type { Metadata } from "next";
import { LiteratureReviewView } from "@/features/literature-review/literature-review-view";

export const metadata: Metadata = { title: "Literature Review" };

export default function Page() {
  return <LiteratureReviewView />;
}
