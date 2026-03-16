import { Message } from "@workspace/api-client-react";
import { formatTime, cn } from "@/lib/utils";
import { Check, CheckCheck, Play } from "lucide-react";

interface MessageBubbleProps {
  message: Message;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isMe = message.fromMe;

  return (
    <div className={cn("flex w-full mb-1 px-4 md:px-[5%]", isMe ? "justify-end" : "justify-start")}>
      <div 
        className={cn(
          "max-w-[85%] md:max-w-[65%] rounded-lg p-1.5 relative shadow-sm text-sm group",
          isMe 
            ? "bg-primary text-primary-foreground rounded-tr-none" 
            : "bg-card text-card-foreground rounded-tl-none border border-border/30"
        )}
      >
        {/* Tail */}
        <div className={cn(
          "absolute top-0 w-3 h-3",
          isMe ? "-right-2 bg-primary [clip-path:polygon(0_0,0_100%,100%_0)]" : "-left-2 bg-card border-t border-l border-border/30 [clip-path:polygon(0_0,100%_100%,100%_0)]"
        )} />

        <div className="flex flex-col px-1.5 pt-1">
          {message.mediaUrl && (
            <div className="mb-2 relative rounded-md overflow-hidden bg-black/10">
              {message.mediaType === "video" ? (
                <>
                  <video src={message.mediaUrl} className="w-full max-h-64 object-contain" />
                  <div className="absolute inset-0 flex items-center justify-center bg-black/20">
                    <div className="w-12 h-12 bg-black/50 rounded-full flex items-center justify-center backdrop-blur-md cursor-pointer hover:bg-black/70 transition-colors">
                      <Play className="w-5 h-5 text-white ml-1" fill="currentColor" />
                    </div>
                  </div>
                </>
              ) : (
                <img src={message.mediaUrl} alt="Attachment" className="w-full max-h-64 object-contain" />
              )}
            </div>
          )}
          
          {message.body && (
            <span className="leading-relaxed whitespace-pre-wrap break-words pr-12 pb-2">
              {message.body}
            </span>
          )}

          <div className="flex items-center gap-1 absolute bottom-1 right-2 text-[10px] opacity-80 pointer-events-none">
            <span>{formatTime(message.timestamp)}</span>
            {isMe && (
              <span className="ml-0.5">
                {message.status === "sent" && <Check className="w-3.5 h-3.5" />}
                {message.status === "delivered" && <CheckCheck className="w-3.5 h-3.5" />}
                {message.status === "read" && <CheckCheck className="w-3.5 h-3.5 text-blue-300 drop-shadow-sm" />}
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
