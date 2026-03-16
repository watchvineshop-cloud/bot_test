import { Lock } from "lucide-react";

export function WelcomeScreen() {
  return (
    <div className="hidden md:flex flex-col flex-1 items-center justify-center bg-sidebar border-b-[6px] border-primary">
      <div className="max-w-md text-center">
        {/* Placeholder for illustration */}
        <div className="w-64 h-64 mx-auto mb-8 bg-background rounded-full flex items-center justify-center shadow-xl border border-border/50 relative overflow-hidden">
           <div className="absolute inset-0 bg-primary/10 bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-primary/20 to-transparent"></div>
           <svg className="w-32 h-32 text-primary opacity-80" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/>
           </svg>
        </div>
        
        <h2 className="text-3xl font-light text-foreground mb-4 font-sans tracking-tight">WhatsApp Web Clone</h2>
        <p className="text-muted-foreground leading-relaxed mb-10">
          Send and receive messages without keeping your phone online. <br/>
          Use WhatsApp on up to 4 linked devices and 1 phone at the same time.
        </p>
      </div>

      <div className="absolute bottom-10 flex items-center gap-2 text-sm text-muted-foreground/70 font-medium">
        <Lock className="w-3 h-3" />
        End-to-end encrypted
      </div>
    </div>
  );
}
