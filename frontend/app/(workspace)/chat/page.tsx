import type { Metadata } from "next";
import { ChatView } from "@/features/chat/chat-view";

export const metadata: Metadata = { title: "Research Chat" };

export default function ChatPage() {
  return (
    <div className="h-full">
      <ChatView />
    </div>
  );
}
