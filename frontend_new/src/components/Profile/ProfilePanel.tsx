import { useState, useRef } from "react";
import { ArrowLeft, Camera, Moon, Sun, Upload, Check } from "lucide-react";
import { useTheme } from "@/contexts/ThemeContext";
import { useUploadProfilePicture } from "@workspace/api-client-react";
import { Avatar } from "@/components/common/Avatar";
import { cn } from "@/lib/utils";

interface ProfilePanelProps {
  isOpen: boolean;
  onClose: () => void;
}

export function ProfilePanel({ isOpen, onClose }: ProfilePanelProps) {
  const { theme, toggleTheme } = useTheme();
  const [avatar, setAvatar] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const uploadMutation = useUploadProfilePicture();

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    // Local preview immediately
    const objectUrl = URL.createObjectURL(file);
    setAvatar(objectUrl);

    try {
      const res = await uploadMutation.mutateAsync({ data: { file } });
      if (res.success) {
        setAvatar(res.avatarUrl);
      }
    } catch (err) {
      console.error("Upload failed", err);
    }
  };

  return (
    <div 
      className={cn(
        "absolute inset-y-0 left-0 w-full bg-sidebar z-50 transform transition-transform duration-300 ease-out flex flex-col shadow-2xl",
        isOpen ? "translate-x-0" : "-translate-x-full"
      )}
    >
      <div className="h-[108px] bg-primary flex items-end px-5 pb-4 text-primary-foreground shrink-0 shadow-md">
        <div className="flex items-center gap-6">
          <button onClick={onClose} className="p-1 hover:bg-black/10 rounded-full transition-colors">
            <ArrowLeft className="w-6 h-6" />
          </button>
          <h1 className="text-xl font-semibold">Profile</h1>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto bg-background/50">
        <div className="py-8 flex justify-center">
          <div 
            className="relative group cursor-pointer rounded-full"
            onClick={() => fileInputRef.current?.click()}
          >
            <Avatar name="My Profile" url={avatar} size="xl" className="shadow-lg" />
            <div className="absolute inset-0 bg-black/40 rounded-full flex flex-col items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity">
              {uploadMutation.isPending ? (
                <div className="text-white flex flex-col items-center">
                  <Upload className="w-8 h-8 mb-2 animate-bounce" />
                </div>
              ) : (
                <div className="text-white flex flex-col items-center text-xs font-semibold text-center px-4">
                  <Camera className="w-6 h-6 mb-2" />
                  CHANGE<br/>PROFILE PHOTO
                </div>
              )}
            </div>
            <input 
              type="file" 
              ref={fileInputRef} 
              className="hidden" 
              accept="image/*"
              onChange={handleFileChange}
            />
          </div>
        </div>

        <div className="px-6 py-4 bg-sidebar shadow-sm mb-4">
          <div className="text-sm font-medium text-primary mb-2">Your name</div>
          <div className="flex justify-between items-center text-sidebar-foreground">
            <span className="text-lg">Business Owner</span>
          </div>
          <p className="text-xs text-muted-foreground mt-4 leading-relaxed">
            This is not your username or pin. This name will be visible to your WhatsApp contacts.
          </p>
        </div>

        <div className="px-6 py-4 bg-sidebar shadow-sm mb-4">
          <div className="text-sm font-medium text-primary mb-2">About</div>
          <div className="text-sidebar-foreground text-lg">Available</div>
        </div>

        <div className="px-6 py-4 bg-sidebar shadow-sm flex justify-between items-center cursor-pointer hover:bg-sidebar-accent/50 transition-colors" onClick={toggleTheme}>
          <div>
            <div className="text-sidebar-foreground text-lg font-medium">Theme</div>
            <div className="text-sm text-muted-foreground capitalize">{theme} mode</div>
          </div>
          <div className="p-3 bg-background rounded-full text-primary">
            {theme === "dark" ? <Moon className="w-6 h-6" /> : <Sun className="w-6 h-6" />}
          </div>
        </div>
      </div>
    </div>
  );
}
