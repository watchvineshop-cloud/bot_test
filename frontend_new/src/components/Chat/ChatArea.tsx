import { useEffect, useRef, useMemo } from "react";
import { useGetChatMessages, useGetChats } from "@workspace/api-client-react";
import { Avatar } from "@/components/common/Avatar";
import { MessageBubble } from "./MessageBubble";
import { MessageInput } from "./MessageInput";
import { formatDate } from "@/lib/utils";
import { Search, MoreVertical, Video, Phone, ArrowLeft, Loader2 } from "lucide-react";
import { Link } from "wouter";

interface ChatAreaProps {
  chatId: string;
}

export function ChatArea({ chatId }: ChatAreaProps) {
  const { data: messages, isLoading: loadingMessages } = useGetChatMessages(chatId);
  const { data: chats } = useGetChats();
  const bottomRef = useRef<HTMLDivElement>(null);

  const chat = chats?.find(c => c.id === chatId);

  // Group messages by date
  const groupedMessages = useMemo(() => {
    if (!messages) return [];
    
    const groups: { date: string, msgs: typeof messages }[] = [];
    let currentDate = "";
    
    messages.forEach(msg => {
      const date = formatDate(msg.timestamp);
      if (date !== currentDate) {
        currentDate = date;
        groups.push({ date, msgs: [msg] });
      } else {
        groups[groups.length - 1].msgs.push(msg);
      }
    });
    
    return groups;
  }, [messages]);

  // Scroll to bottom on new messages
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages?.length]);

  if (!chat) return null;

  return (
    <div className="flex-1 flex flex-col h-full bg-background relative z-10 w-full animate-in fade-in zoom-in-95 duration-200">
      {/* Chat Header */}
      <div className="h-16 bg-sidebar border-b border-sidebar-border px-4 flex items-center justify-between shrink-0 shadow-sm z-20">
        <div className="flex items-center gap-3">
          <Link href="/" className="md:hidden p-2 -ml-2 text-muted-foreground hover:bg-black/5 rounded-full">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <Avatar name={chat.name} url={chat.avatarUrl} className="cursor-pointer" />
          <div className="flex flex-col">
            <h2 className="font-semibold text-sidebar-foreground tracking-tight">{chat.name}</h2>
            {chat.isOnline ? (
              <span className="text-xs text-primary font-medium">online</span>
            ) : (
              <span className="text-xs text-muted-foreground">
                last seen {formatDate(chat.lastMessageTime)} at {new Date(chat.lastMessageTime).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2 text-sidebar-foreground">
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors hidden sm:block">
            <Video className="w-5 h-5 text-muted-foreground" />
          </button>
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors hidden sm:block">
            <Phone className="w-4 h-4 text-muted-foreground" />
          </button>
          <div className="w-px h-6 bg-border/50 mx-1 hidden sm:block"></div>
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors">
            <Search className="w-5 h-5 text-muted-foreground" />
          </button>
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors">
            <MoreVertical className="w-5 h-5 text-muted-foreground" />
          </button>
        </div>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto chat-bg relative flex flex-col">
        {loadingMessages ? (
          <div className="flex-1 flex justify-center items-center">
            <Loader2 className="w-8 h-8 animate-spin text-primary" />
          </div>
        ) : (
          <div className="py-6 flex flex-col gap-2 min-h-full justify-end">
            {groupedMessages.map((group, i) => (
              <div key={group.date} className="flex flex-col">
                <div className="flex justify-center my-4 sticky top-4 z-10 pointer-events-none">
                  <span className="bg-card/90 backdrop-blur-md text-card-foreground text-xs font-medium px-3 py-1.5 rounded-full shadow-sm border border-border/40 pointer-events-auto">
                    {group.date}
                  </span>
                </div>
                {group.msgs.map(msg => (
                  <MessageBubble key={msg.id} message={msg} />
                ))}
              </div>
            ))}
            <div ref={bottomRef} className="h-4" />
          </div>
        )}
      </div>

      {/* Input Area */}
      <MessageInput chatId={chatId} />
    </div>
  );
}
