import {
  BarChart3,
  BookOpenText,
  FlaskConical,
  GitCompareArrows,
  LayoutDashboard,
  Library,
  MessageSquareText,
  Settings,
  Telescope,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
  description: string;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard, description: "Overview of your research collection" },
  { href: "/workspace", label: "Workspace", icon: Library, description: "Upload, select and analyse papers" },
  { href: "/chat", label: "Research Chat", icon: MessageSquareText, description: "Ask questions across your papers" },
  { href: "/literature-review", label: "Literature Review", icon: BookOpenText, description: "Structured review grounded in your papers" },
  { href: "/research-gaps", label: "Research Gaps", icon: Telescope, description: "Evidence-backed gaps and hypotheses" },
  { href: "/comparison", label: "Paper Comparison", icon: GitCompareArrows, description: "Side-by-side comparison matrix" },
  { href: "/evaluation", label: "Evaluation", icon: FlaskConical, description: "Measured retrieval and answer quality" },
  { href: "/settings", label: "Settings", icon: Settings, description: "Models, offline status and preferences" },
];

export const ANALYTICS_ICON = BarChart3;

export function titleForPath(pathname: string): string {
  if (pathname.startsWith("/papers/")) return "Paper";
  const match = [...NAV_ITEMS].reverse().find((n) => (n.href === "/" ? pathname === "/" : pathname.startsWith(n.href)));
  return match?.label ?? "Research Assistant";
}
