import { useRoute } from "wouter";
import { Sidebar } from "@/components/Sidebar/Sidebar";
import { ChatArea } from "@/components/Chat/ChatArea";
import { WelcomeScreen } from "@/components/Chat/WelcomeScreen";
import { useSocket } from "@/hooks/useSocket";
import { cn } from "@/lib/utils";

export function Home() {
  const [match, params] = useRoute("/chat/:id");
  const chatId = match ? params.id : null;
  
  // Initialize socket connection at app root
  useSocket();

  return (
    <div className="h-screen w-full flex overflow-hidden bg-background">
      {/* Mobile visibility toggle: Sidebar is hidden if a chat is active */}
      <div className={cn(
        "h-full transition-all duration-300 ease-in-out shrink-0",
        chatId ? "hidden md:block" : "w-full md:w-auto"
      )}>
        <Sidebar />
      </div>

      {/* Chat Area / Welcome Screen */}
      <div className={cn(
        "flex-1 h-full relative",
        !chatId ? "hidden md:flex" : "flex"
      )}>
        {chatId ? <ChatArea chatId={chatId} /> : <WelcomeScreen />}
      </div>
    </div>
  );
}
