import { useState } from "react";
import { MessageSquare, Package, Users, MoreVertical, Edit } from "lucide-react";
import { ChatList } from "./ChatList";
import { OrderList } from "./OrderList";
import { CustomerList } from "./CustomerList";
import { Avatar } from "@/components/common/Avatar";
import { ProfilePanel } from "../Profile/ProfilePanel";
import { cn } from "@/lib/utils";

type Tab = "chats" | "orders" | "customers";

export function Sidebar() {
  const [activeTab, setActiveTab] = useState<Tab>("chats");
  const [isProfileOpen, setIsProfileOpen] = useState(false);

  return (
    <div className="w-full md:w-[380px] lg:w-[420px] h-full flex flex-col border-r border-sidebar-border bg-sidebar relative shrink-0 overflow-hidden shadow-xl md:shadow-none z-20">
      {/* Header */}
      <div className="h-16 bg-sidebar px-4 flex items-center justify-between shrink-0 border-b border-sidebar-border">
        <div className="flex items-center gap-3">
          <Avatar 
            name="Business User" 
            size="sm" 
            className="cursor-pointer hover:ring-2 hover:ring-primary/50 transition-all"
            onClick={() => setIsProfileOpen(true)}
          />
          <h1 className="font-semibold text-sidebar-foreground tracking-tight">WhatsApp</h1>
        </div>
        
        <div className="flex items-center gap-1 text-sidebar-foreground">
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors">
            <Edit className="w-5 h-5 text-muted-foreground" />
          </button>
          <button className="p-2 hover:bg-sidebar-accent rounded-full transition-colors">
            <MoreVertical className="w-5 h-5 text-muted-foreground" />
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex bg-sidebar px-2 pt-2 gap-1 border-b border-sidebar-border shrink-0">
        <button 
          onClick={() => setActiveTab("chats")}
          className={cn(
            "flex-1 py-2.5 flex justify-center items-center gap-2 rounded-t-xl text-sm font-medium transition-all relative",
            activeTab === "chats" 
              ? "text-primary bg-background shadow-[0_-2px_10px_rgba(0,0,0,0.02)]" 
              : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          )}
        >
          <MessageSquare className="w-4 h-4" />
          Chats
          {activeTab === "chats" && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-primary" />}
        </button>
        
        <button 
          onClick={() => setActiveTab("orders")}
          className={cn(
            "flex-1 py-2.5 flex justify-center items-center gap-2 rounded-t-xl text-sm font-medium transition-all relative",
            activeTab === "orders" 
              ? "text-primary bg-background shadow-[0_-2px_10px_rgba(0,0,0,0.02)]" 
              : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          )}
        >
          <Package className="w-4 h-4" />
          Orders
          {activeTab === "orders" && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-primary" />}
        </button>

        <button 
          onClick={() => setActiveTab("customers")}
          className={cn(
            "flex-1 py-2.5 flex justify-center items-center gap-2 rounded-t-xl text-sm font-medium transition-all relative",
            activeTab === "customers" 
              ? "text-primary bg-background shadow-[0_-2px_10px_rgba(0,0,0,0.02)]" 
              : "text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-foreground"
          )}
        >
          <Users className="w-4 h-4" />
          Customers
          {activeTab === "customers" && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-primary" />}
        </button>
      </div>

      {/* Tab Content */}
      <div className="flex-1 overflow-hidden relative bg-background">
        <div className={cn("absolute inset-0 transition-opacity duration-300", activeTab === "chats" ? "opacity-100 z-10" : "opacity-0 z-0 pointer-events-none")}>
          <ChatList />
        </div>
        <div className={cn("absolute inset-0 transition-opacity duration-300", activeTab === "orders" ? "opacity-100 z-10" : "opacity-0 z-0 pointer-events-none")}>
          <OrderList />
        </div>
        <div className={cn("absolute inset-0 transition-opacity duration-300", activeTab === "customers" ? "opacity-100 z-10" : "opacity-0 z-0 pointer-events-none")}>
          <CustomerList />
        </div>
      </div>

      {/* Profile Overlay */}
      <ProfilePanel isOpen={isProfileOpen} onClose={() => setIsProfileOpen(false)} />
    </div>
  );
}
