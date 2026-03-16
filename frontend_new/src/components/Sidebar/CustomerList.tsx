import { useGetCustomers } from "@workspace/api-client-react";
import { Avatar } from "@/components/common/Avatar";
import { formatTime } from "@/lib/utils";
import { Users, Download, Search, Loader2 } from "lucide-react";
import { useState } from "react";
import { format } from "date-fns";

export function CustomerList() {
  const { data: customers, isLoading } = useGetCustomers();
  const [search, setSearch] = useState("");

  const filteredCustomers = customers?.filter(c => 
    c.name.toLowerCase().includes(search.toLowerCase()) || 
    c.phone.includes(search)
  );

  const handleDownloadCsv = () => {
    // Directly navigate to the endpoint which returns file attachment
    window.location.href = "/api/customers?export=csv";
  };

  return (
    <div className="flex flex-col h-full bg-sidebar">
      <div className="p-4 bg-sidebar border-b border-sidebar-border">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-bold text-sidebar-foreground flex items-center gap-2">
            <Users className="w-5 h-5 text-primary" />
            Customers
          </h2>
          <button 
            onClick={handleDownloadCsv}
            className="flex items-center gap-2 text-xs font-semibold bg-primary/10 text-primary hover:bg-primary/20 px-3 py-1.5 rounded-lg transition-colors"
          >
            <Download className="w-3 h-3" />
            CSV
          </button>
        </div>
        
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
          <input
            type="text"
            placeholder="Search customers..."
            className="w-full pl-10 pr-4 py-2 bg-background/50 border-none rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary/20 text-sidebar-foreground placeholder:text-muted-foreground"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        {isLoading ? (
           <div className="flex justify-center py-8">
             <Loader2 className="w-6 h-6 animate-spin text-primary" />
           </div>
        ) : filteredCustomers?.length === 0 ? (
          <div className="text-center py-10 text-muted-foreground">No customers found</div>
        ) : (
          <div className="divide-y divide-border/30">
            {filteredCustomers?.map(customer => (
              <div key={customer.id} className="p-4 hover:bg-sidebar-accent/30 transition-colors flex items-center gap-4">
                <Avatar name={customer.name} />
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-sidebar-foreground truncate">{customer.name}</h3>
                  <p className="text-sm text-muted-foreground font-mono mt-0.5">{customer.phone}</p>
                </div>
                <div className="text-right flex flex-col items-end">
                  <span className="font-bold text-primary text-sm">₹{customer.totalSpent.toLocaleString()}</span>
                  <span className="text-xs text-muted-foreground mt-0.5">{customer.totalOrders} orders</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
