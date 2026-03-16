import { useEffect, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";
import { useQueryClient } from "@tanstack/react-query";
import { getGetChatMessagesQueryKey, getGetChatsQueryKey, getGetOrdersQueryKey } from "@workspace/api-client-react";
import { Message, Chat } from "@workspace/api-client-react";

export function useSocket() {
  const socketRef = useRef<Socket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const queryClient = useQueryClient();

  useEffect(() => {
    // Connect to origin (or proxy)
    const socket = io(window.location.origin, {
      reconnectionAttempts: 5,
      reconnectionDelay: 1000,
    });
    
    socketRef.current = socket;

    socket.on("connect", () => setIsConnected(true));
    socket.on("disconnect", () => setIsConnected(false));

    socket.on("new_message", (message: Message) => {
      // 1. Add message to active chat
      const messagesKey = getGetChatMessagesQueryKey(message.chatId);
      queryClient.setQueryData<Message[]>(messagesKey, (old) => {
        if (!old) return [message];
        if (old.some(m => m.id === message.id)) return old; // Prevent dupes
        return [...old, message];
      });

      // 2. Update chat list (move to top, update last message)
      const chatsKey = getGetChatsQueryKey();
      queryClient.setQueryData<Chat[]>(chatsKey, (old) => {
        if (!old) return old;
        const index = old.findIndex((c) => c.id === message.chatId);
        if (index === -1) return old; // New chat scenario could be handled via invalidation

        const updatedChat = {
          ...old[index],
          lastMessage: message.body,
          lastMessageTime: message.timestamp,
          unreadCount: message.fromMe ? old[index].unreadCount : old[index].unreadCount + 1,
        };

        const newChats = [...old];
        newChats.splice(index, 1);
        newChats.unshift(updatedChat);
        return newChats;
      });
    });

    socket.on("chat_read", ({ chatId }: { chatId: string }) => {
      const chatsKey = getGetChatsQueryKey();
      queryClient.setQueryData<Chat[]>(chatsKey, (old) => {
        if (!old) return old;
        return old.map(c => c.id === chatId ? { ...c, unreadCount: 0 } : c);
      });
    });

    socket.on("new_order", () => {
      queryClient.invalidateQueries({ queryKey: getGetOrdersQueryKey() });
    });

    return () => {
      socket.disconnect();
    };
  }, [queryClient]);

  return { socket: socketRef.current, isConnected };
}
