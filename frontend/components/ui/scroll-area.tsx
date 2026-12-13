import { cn } from "@/lib/utils";

/** Native overflow scrolling with a slim scrollbar — lighter and more robust than a JS scroll area. */
export function ScrollArea({ className, ...props }: React.ComponentProps<"div">) {
  return <div className={cn("scrollbar-thin overflow-auto", className)} {...props} />;
}
