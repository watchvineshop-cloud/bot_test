import { useGetChats } from "@workspace/api-client-react";
import { Avatar } from "@/components/common/Avatar";
import { formatTime, cn } from "@/lib/utils";
import { Link, useRoute } from "wouter";
import { Search, Loader2 } from "lucide-react";
import { useState } from "react";

export function ChatList() {
  const { data: chats, isLoading } = useGetChats();
  const [match, params] = useRoute("/chat/:id");
  const activeChatId = match ? params.id : null;
  const [search, setSearch] = useState("");

  const filteredChats = chats?.filter(chat => 
    chat.name.toLowerCase().includes(search.toLowerCase()) || 
    chat.lastMessage.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="flex flex-col h-full bg-sidebar">
      <div className="p-3 bg-sidebar border-b border-sidebar-border backdrop-blur-md sticky top-0 z-10">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search or start new chat"
            className="w-full pl-10 pr-4 py-2 bg-background/50 border-none rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 transition-all text-sidebar-foreground placeholder:text-muted-foreground shadow-sm"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto overflow-x-hidden">
        {isLoading ? (
          <div className="flex justify-center items-center h-32">
            <Loader2 className="w-6 h-6 animate-spin text-primary" />
          </div>
        ) : filteredChats?.length === 0 ? (
          <div className="p-8 text-center text-muted-foreground">
            <p>No chats found</p>
          </div>
        ) : (
          <div className="pb-4">
            {filteredChats?.map((chat) => (
              <Link key={chat.id} href={`/chat/${chat.id}`} className="block">
                <div
                  className={cn(
                    "flex items-center px-4 py-3 cursor-pointer transition-all duration-200 gap-4 group",
                    activeChatId === chat.id
                      ? "bg-primary/10"
                      : "hover:bg-sidebar-accent/50"
                  )}
                >
                  <div className="relative">
                    <Avatar name={chat.name} url={chat.avatarUrl} />
                    {chat.isOnline && (
                      <div className="absolute bottom-0 right-0 w-3 h-3 bg-green-500 border-2 border-sidebar rounded-full shadow-sm"></div>
                    )}
                  </div>
                  
                  <div className="flex-1 min-w-0 border-b border-border/40 pb-3 group-last:border-none">
                    <div className="flex justify-between items-baseline mb-1">
                      <h3 className="font-semibold text-sidebar-foreground truncate">{chat.name}</h3>
                      <span className={cn(
                        "text-xs whitespace-nowrap ml-2",
                        chat.unreadCount > 0 ? "text-primary font-semibold" : "text-muted-foreground"
                      )}>
                        {formatTime(chat.lastMessageTime)}
                      </span>
                    </div>
                    <div className="flex justify-between items-center">
                      <p className="text-sm text-muted-foreground truncate mr-2">
                        {chat.lastMessage}
                      </p>
                      {chat.unreadCount > 0 && (
                        <span className="bg-primary text-primary-foreground text-xs font-bold w-5 h-5 flex items-center justify-center rounded-full shrink-0 shadow-sm">
                          {chat.unreadCount}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
