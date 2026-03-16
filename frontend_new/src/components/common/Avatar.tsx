import { getAvatarColor, getInitials, cn } from "@/lib/utils";

interface AvatarProps {
  name: string;
  url?: string | null;
  size?: "sm" | "md" | "lg" | "xl";
  className?: string;
  onClick?: () => void;
}

export function Avatar({ name, url, size = "md", className, onClick }: AvatarProps) {
  const sizeClasses = {
    sm: "w-8 h-8 text-xs",
    md: "w-12 h-12 text-sm",
    lg: "w-16 h-16 text-xl",
    xl: "w-32 h-32 text-4xl"
  };

  const bgColor = getAvatarColor(name);

  return (
    <div
      onClick={onClick}
      className={cn(
        "relative rounded-full flex items-center justify-center shrink-0 overflow-hidden font-medium text-white shadow-sm transition-transform",
        sizeClasses[size],
        url ? "bg-muted" : bgColor,
        onClick && "cursor-pointer hover:opacity-90 active:scale-95",
        className
      )}
    >
      {url ? (
        <img src={url} alt={name} className="w-full h-full object-cover" />
      ) : (
        <span>{getInitials(name)}</span>
      )}
    </div>
  );
}
