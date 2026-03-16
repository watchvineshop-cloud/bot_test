import { useState, useRef } from "react";
import { useSendMessage, useSendMedia } from "@workspace/api-client-react";
import { Paperclip, Smile, Send, Mic, X } from "lucide-react";

interface MessageInputProps {
  chatId: string;
}

export function MessageInput({ chatId }: MessageInputProps) {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  
  const sendMessageMutation = useSendMessage();
  const sendMediaMutation = useSendMedia();

  const handleSend = async (e?: React.FormEvent) => {
    e?.preventDefault();
    
    if (file) {
      await sendMediaMutation.mutateAsync({ chatId, data: { file } });
      setFile(null);
    } 
    
    if (text.trim()) {
      await sendMessageMutation.mutateAsync({ chatId, data: { body: text.trim() } });
      setText("");
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="bg-sidebar border-t border-sidebar-border px-4 py-3 flex flex-col">
      {file && (
        <div className="mb-3 p-3 bg-card rounded-xl border border-border flex items-center justify-between shadow-sm animate-in slide-in-from-bottom-2">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-primary/10 text-primary rounded-lg flex items-center justify-center font-bold text-xs uppercase">
              {file.name.split('.').pop() || 'FILE'}
            </div>
            <div className="flex-col">
               <span className="text-sm font-medium text-foreground line-clamp-1">{file.name}</span>
               <span className="text-xs text-muted-foreground">{(file.size / 1024).toFixed(1)} KB</span>
            </div>
          </div>
          <button 
            onClick={() => setFile(null)}
            className="p-1.5 hover:bg-destructive/10 text-destructive rounded-full transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <div className="flex items-end gap-2">
        <button 
          className="p-2.5 text-muted-foreground hover:text-foreground transition-colors shrink-0"
          type="button"
        >
          <Smile className="w-6 h-6" />
        </button>
        
        <button 
          onClick={() => fileInputRef.current?.click()}
          className="p-2.5 text-muted-foreground hover:text-foreground transition-colors shrink-0"
          type="button"
        >
          <Paperclip className="w-6 h-6" />
        </button>
        <input 
          type="file" 
          className="hidden" 
          ref={fileInputRef} 
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />

        <div className="flex-1 min-h-[44px] max-h-32 bg-background rounded-xl flex items-center border border-transparent focus-within:border-primary/30 focus-within:shadow-sm transition-all overflow-hidden relative px-2">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Type a message"
            className="w-full bg-transparent border-none py-2.5 px-2 text-foreground focus:outline-none resize-none min-h-[44px] max-h-32 leading-relaxed"
            rows={1}
            style={{ minHeight: '44px' }}
          />
        </div>

        {text.trim() || file ? (
          <button 
            onClick={handleSend}
            disabled={sendMessageMutation.isPending || sendMediaMutation.isPending}
            className="p-3 bg-primary text-primary-foreground rounded-full shadow-md hover:bg-primary/90 hover:shadow-lg active:scale-95 transition-all shrink-0 ml-1 disabled:opacity-50"
          >
            <Send className="w-5 h-5 ml-0.5" />
          </button>
        ) : (
          <button className="p-3 text-muted-foreground hover:text-foreground transition-colors shrink-0 ml-1">
            <Mic className="w-6 h-6" />
          </button>
        )}
      </div>
    </div>
  );
}
