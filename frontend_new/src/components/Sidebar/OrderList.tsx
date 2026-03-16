import { useGetOrders } from "@workspace/api-client-react";
import { formatTime, cn } from "@/lib/utils";
import { Package, Search, Filter, Loader2 } from "lucide-react";
import { useState } from "react";

export function OrderList() {
  const { data: orders, isLoading } = useGetOrders();
  const [search, setSearch] = useState("");

  const filteredOrders = orders?.filter(order => 
    order.customerName.toLowerCase().includes(search.toLowerCase()) || 
    order.id.toLowerCase().includes(search.toLowerCase())
  );

  const getStatusColor = (status: string) => {
    switch (status) {
      case "Pending": return "bg-yellow-500/10 text-yellow-600 dark:text-yellow-400 border-yellow-500/20";
      case "Confirmed": return "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20";
      case "Shipped": return "bg-orange-500/10 text-orange-600 dark:text-orange-400 border-orange-500/20";
      case "Delivered": return "bg-green-500/10 text-green-600 dark:text-green-400 border-green-500/20";
      case "Cancelled": return "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/20";
      default: return "bg-gray-500/10 text-gray-600 border-gray-500/20";
    }
  };

  return (
    <div className="flex flex-col h-full bg-sidebar">
      <div className="p-4 bg-sidebar border-b border-sidebar-border">
        <h2 className="text-xl font-bold text-sidebar-foreground flex items-center gap-2 mb-4">
          <Package className="w-5 h-5 text-primary" />
          Orders
        </h2>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search orders..."
              className="w-full pl-10 pr-4 py-2 bg-background/50 border-none rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 text-sidebar-foreground placeholder:text-muted-foreground"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <button className="p-2 bg-background/50 rounded-xl hover:bg-background transition-colors text-muted-foreground">
            <Filter className="w-5 h-5" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-3">
        {isLoading ? (
           <div className="flex justify-center py-8">
             <Loader2 className="w-6 h-6 animate-spin text-primary" />
           </div>
        ) : filteredOrders?.length === 0 ? (
          <div className="text-center py-10 text-muted-foreground">No orders found</div>
        ) : (
          filteredOrders?.map(order => (
            <div key={order.id} className="bg-card rounded-xl p-4 shadow-sm border border-border/50 hover:shadow-md transition-shadow">
              <div className="flex justify-between items-start mb-2">
                <div>
                  <span className="text-xs font-mono text-muted-foreground block">#{order.id.slice(0,8).toUpperCase()}</span>
                  <span className="font-semibold text-card-foreground">{order.customerName}</span>
                </div>
                <span className={cn("text-xs px-2.5 py-1 rounded-full border font-medium", getStatusColor(order.status))}>
                  {order.status}
                </span>
              </div>
              
              <div className="text-sm text-muted-foreground mb-3 line-clamp-1">
                {order.items.join(", ")}
              </div>
              
              <div className="flex justify-between items-center pt-3 border-t border-border/40">
                <span className="font-bold text-foreground">₹{order.total.toLocaleString()}</span>
                <span className="text-xs text-muted-foreground">{formatTime(order.createdAt)}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
