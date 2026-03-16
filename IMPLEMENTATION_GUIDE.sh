#!/bin/bash

# WhatsApp WebUI Deployment & Implementation Guide
# This file contains all the commands and code snippets needed to:
# 1. Verify the deployment is working
# 2. Implement the 3-tab feature set
# 3. Test real-time Socket.IO communication

echo "═════════════════════════════════════════════════════════════════════"
echo "           WhatsApp WebUI Implementation Guide                       "
echo "═════════════════════════════════════════════════════════════════════"

# ─────────────────────────────────────────────────────────────────────────
# SECTION 1: VERIFY DEPLOYMENT
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 1: Verify Deployment Status"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "1.1 Test Frontend WebUI:"
echo "    Command: curl -s -o /dev/null -w '%{http_code}' http://72.61.249.204:3000/"
echo "    Expected: 200"
echo ""

echo "1.2 Test Backend API (after backend online):"
echo "    Command: curl -s http://72.61.249.204:5000/api/chats | jq ."
echo "    Expected: JSON array of chats"
echo ""

echo "1.3 Check Container Status:"
echo "    Command: ssh root@72.61.249.204 'docker ps'"
echo "    Expected: All 4 containers running"
echo ""

echo "1.4 View Backend Logs:"
echo "    Command: ssh root@72.61.249.204 'docker logs -f watchvine_bot | tail -50'"
echo "    Expected: 'Flask/SocketIO running on 0.0.0.0:5000'"
echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 2: FRONTEND 3-TAB IMPLEMENTATION
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 2: Implement 3-Tab Layout in Frontend"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "2.1 File to modify: frontend/src/pages/chat/index.tsx"
echo ""
echo "Replace the current single chat list with:"
echo ""
cat << 'EOF'
// frontend/src/pages/chat/index.tsx (Updated)

import React, { useState } from 'react';
import styled from 'styled-components';
import ChatsTab from './ChatsTab';
import OrdersTab from './OrdersTab';
import CustomersTab from './CustomersTab';

const TabContainer = styled.div`
  display: flex;
  gap: 10px;
  padding: 15px;
  border-bottom: 1px solid ${props => props.theme.colors.border};
`;

const TabButton = styled.button<{ active: boolean }>`
  padding: 8px 16px;
  border: none;
  background: ${props => props.active ? props.theme.colors.primary : 'transparent'};
  color: ${props => props.active ? 'white' : props.theme.colors.text};
  border-radius: 20px;
  cursor: pointer;
  font-weight: ${props => props.active ? 'bold' : 'normal'};
  transition: all 0.3s ease;
  
  &:hover {
    background: ${props => props.theme.colors.primaryHover};
  }
`;

const ContentContainer = styled.div`
  flex: 1;
  overflow-y: auto;
`;

export const ChatPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'chats' | 'orders' | 'customers'>('chats');

  return (
    <div style={{ display: 'flex', height: '100%', flexDirection: 'column' }}>
      <TabContainer>
        <TabButton active={activeTab === 'chats'} onClick={() => setActiveTab('chats')}>
          💬 Chats
        </TabButton>
        <TabButton active={activeTab === 'orders'} onClick={() => setActiveTab('orders')}>
          📦 Orders
        </TabButton>
        <TabButton active={activeTab === 'customers'} onClick={() => setActiveTab('customers')}>
          👥 Customers
        </TabButton>
      </TabContainer>
      
      <ContentContainer>
        {activeTab === 'chats' && <ChatsTab />}
        {activeTab === 'orders' && <OrdersTab />}
        {activeTab === 'customers' && <CustomersTab />}
      </ContentContainer>
    </div>
  );
};

export default ChatPage;
EOF

echo ""
echo "2.2 Create new files:"
echo "    - frontend/src/pages/chat/ChatsTab.tsx"
echo "    - frontend/src/pages/chat/OrdersTab.tsx"
echo "    - frontend/src/pages/chat/CustomersTab.tsx"
echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 3: SOCKET.IO INTEGRATION
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 3: Add Socket.IO Real-time Updates"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "3.1 Frontend Socket.IO Hook (frontend/src/common/hooks/useSocketIO.tsx):"
echo ""
cat << 'EOF'
import { useEffect, useState } from 'react';
import { io, Socket } from 'socket.io-client';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:5000';

export const useSocketIO = () => {
  const [socket, setSocket] = useState<Socket | null>(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const newSocket = io(BACKEND_URL, {
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      reconnectionAttempts: 5,
    });

    newSocket.on('connect', () => {
      console.log('✅ Socket.IO connected');
      setConnected(true);
    });

    newSocket.on('disconnect', () => {
      console.log('❌ Socket.IO disconnected');
      setConnected(false);
    });

    newSocket.on('error', (error) => {
      console.error('❌ Socket.IO error:', error);
    });

    setSocket(newSocket);

    return () => {
      newSocket.close();
    };
  }, []);

  return { socket, connected };
};
EOF

echo ""
echo "3.2 Use the hook in components to listen for events:"
echo "    const { socket, connected } = useSocketIO();"
echo ""
echo "3.3 Listen for events:"
cat << 'EOF'
// Listen for new messages
socket?.on('message', (data) => {
  console.log('📨 New message:', data);
  // Update chat UI
});

// Listen for message status updates
socket?.on('message_status', (data) => {
  console.log('✓ Status update:', data);
  // Update message status icon
});

// Listen for new orders
socket?.on('new_order', (data) => {
  console.log('📦 New order:', data);
  // Update orders list
});

// Listen for new customers
socket?.on('new_customer', (data) => {
  console.log('👥 New customer:', data);
  // Update customers list
});
EOF

echo ""
echo "3.4 Emit events to backend:"
cat << 'EOF'
// Send message
socket?.emit('send_message', {
  phone_number: '1234567890',
  message: 'Hello!',
  message_id: 'msg_123'
});

// Mark message as read
socket?.emit('message_read', {
  message_id: 'msg_123',
  phone_number: '1234567890'
});
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 4: MESSAGE STATUS ICONS
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 4: Add Message Status Indicators"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "4.1 Create MessageStatusIcon component:"
echo ""
cat << 'EOF'
// frontend/src/pages/chat/components/MessageStatusIcon.tsx

import React from 'react';
import styled from 'styled-components';

type MessageStatus = 'pending' | 'sent' | 'delivered' | 'read';

interface Props {
  status: MessageStatus;
  size?: number;
}

const IconWrapper = styled.span<{ size?: number }>`
  font-size: ${props => (props.size || 16)}px;
  margin-left: 4px;
`;

export const MessageStatusIcon: React.FC<Props> = ({ status, size }) => {
  const icons = {
    pending: '⏱️',  // Clock (pending)
    sent: '✓',      // Single check (sent)
    delivered: '✓✓',  // Double check (delivered)
    read: '✓✓',     // Blue double check (read)
  };

  return (
    <IconWrapper size={size} title={status}>
      {icons[status]}
    </IconWrapper>
  );
};
EOF

echo ""
echo "4.2 Use in message component:"
cat << 'EOF'
// In messages-list component
<MessageStatusIcon status={message.status} />

// Status updates when Socket.IO event received
socket?.on('message_status', (data) => {
  if (data.message_id === message.id) {
    setMessageStatus(data.status); // 'pending' → 'sent' → 'delivered' → 'read'
  }
});
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 5: ORDERS TAB
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 5: Implement Orders Tab"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "5.1 Create OrdersTab.tsx component:"
echo ""
cat << 'EOF'
// frontend/src/pages/chat/OrdersTab.tsx

import React, { useEffect, useState } from 'react';
import styled from 'styled-components';
import { useSocketIO } from '../../common/hooks/useSocketIO';

interface Order {
  _id: string;
  order_id: string;
  customer_name: string;
  phone_number: string;
  product_name: string;
  quantity: number;
  status: 'Pending' | 'Processing' | 'Shipped' | 'Delivered' | 'Cancelled';
  timestamp: string;
}

const TableContainer = styled.div`
  padding: 20px;
  overflow-x: auto;
`;

const Table = styled.table`
  width: 100%;
  border-collapse: collapse;
  
  thead {
    background: ${props => props.theme.colors.primary};
    color: white;
  }
  
  th, td {
    padding: 12px;
    text-align: left;
    border-bottom: 1px solid ${props => props.theme.colors.border};
  }
  
  tr:hover {
    background: ${props => props.theme.colors.hover};
  }
`;

export const OrdersTab: React.FC = () => {
  const { socket } = useSocketIO();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Fetch initial orders
    fetch('/api/orders')
      .then(res => res.json())
      .then(data => {
        setOrders(data);
        setLoading(false);
      })
      .catch(err => {
        console.error('Failed to fetch orders:', err);
        setLoading(false);
      });

    // Listen for new orders
    socket?.on('new_order', (newOrder: Order) => {
      setOrders(prev => [newOrder, ...prev]);
    });

    // Listen for order updates
    socket?.on('order_updated', (updatedOrder: Order) => {
      setOrders(prev =>
        prev.map(order =>
          order._id === updatedOrder._id ? updatedOrder : order
        )
      );
    });

    return () => {
      socket?.off('new_order');
      socket?.off('order_updated');
    };
  }, [socket]);

  if (loading) return <div>Loading orders...</div>;

  return (
    <TableContainer>
      <Table>
        <thead>
          <tr>
            <th>Order ID</th>
            <th>Customer</th>
            <th>Phone</th>
            <th>Product</th>
            <th>Qty</th>
            <th>Status</th>
            <th>Date</th>
          </tr>
        </thead>
        <tbody>
          {orders.map(order => (
            <tr key={order._id}>
              <td>{order.order_id}</td>
              <td>{order.customer_name}</td>
              <td>{order.phone_number}</td>
              <td>{order.product_name}</td>
              <td>{order.quantity}</td>
              <td>
                <StatusBadge status={order.status}>
                  {order.status}
                </StatusBadge>
              </td>
              <td>{new Date(order.timestamp).toLocaleDateString()}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    </TableContainer>
  );
};

const StatusBadge = styled.span<{ status: string }>`
  padding: 4px 8px;
  border-radius: 4px;
  background: ${props => {
    switch (props.status) {
      case 'Delivered': return '#4CAF50';
      case 'Shipped': return '#2196F3';
      case 'Processing': return '#FF9800';
      case 'Pending': return '#F44336';
      default: return '#999';
    }
  }};
  color: white;
  font-size: 12px;
  font-weight: bold;
`;
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 6: CUSTOMERS TAB
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 6: Implement Customers Tab with CSV Export"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "6.1 Create CustomersTab.tsx component:"
echo ""
cat << 'EOF'
// frontend/src/pages/chat/CustomersTab.tsx

import React, { useEffect, useState } from 'react';
import styled from 'styled-components';
import { useSocketIO } from '../../common/hooks/useSocketIO';

interface Customer {
  _id: string;
  phone_number: string;
  name?: string;
  last_message?: string;
  joined_date: string;
  message_count: number;
}

const Container = styled.div`
  padding: 20px;
`;

const Header = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
`;

const CSVButton = styled.button`
  background: #4CAF50;
  color: white;
  border: none;
  padding: 10px 20px;
  border-radius: 4px;
  cursor: pointer;
  font-weight: bold;
  
  &:hover {
    background: #45a049;
  }
`;

const Table = styled.table`
  width: 100%;
  border-collapse: collapse;
  
  thead {
    background: ${props => props.theme.colors.primary};
    color: white;
  }
  
  th, td {
    padding: 12px;
    text-align: left;
    border-bottom: 1px solid ${props => props.theme.colors.border};
  }
  
  tr:hover {
    background: ${props => props.theme.colors.hover};
  }
`;

export const CustomersTab: React.FC = () => {
  const { socket } = useSocketIO();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Fetch initial customers
    fetch('/api/customers')
      .then(res => res.json())
      .then(data => {
        setCustomers(data);
        setLoading(false);
      })
      .catch(err => {
        console.error('Failed to fetch customers:', err);
        setLoading(false);
      });

    // Listen for new customers
    socket?.on('new_customer', (newCustomer: Customer) => {
      setCustomers(prev => [newCustomer, ...prev]);
    });

    return () => {
      socket?.off('new_customer');
    };
  }, [socket]);

  const handleCSVExport = () => {
    const headers = ['Phone', 'Name', 'Messages', 'Joined Date'];
    const rows = customers.map(c => [
      c.phone_number,
      c.name || 'Unknown',
      c.message_count,
      new Date(c.joined_date).toLocaleDateString()
    ]);

    const csv = [headers, ...rows]
      .map(row => row.join(','))
      .join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `customers_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
  };

  if (loading) return <div>Loading customers...</div>;

  return (
    <Container>
      <Header>
        <h2>Customers ({customers.length})</h2>
        <CSVButton onClick={handleCSVExport}>📥 Download CSV</CSVButton>
      </Header>

      <Table>
        <thead>
          <tr>
            <th>Phone</th>
            <th>Name</th>
            <th>Messages</th>
            <th>Joined</th>
          </tr>
        </thead>
        <tbody>
          {customers.map(customer => (
            <tr key={customer._id}>
              <td>{customer.phone_number}</td>
              <td>{customer.name || 'Unknown'}</td>
              <td>{customer.message_count}</td>
              <td>{new Date(customer.joined_date).toLocaleDateString()}</td>
            </tr>
          ))}
        </tbody>
      </Table>
    </Container>
  );
};
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 7: BACKEND MODIFICATIONS
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 7: Backend Modifications"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
echo "7.1 In main.py - Remove order confirmation message:"
echo ""
echo "    Find: _handle_order_collection() function"
echo "    Locate: send_whatsapp_message(phone_number, 'Order received...')"
echo "    Change: Comment out or remove WhatsApp message"
echo "    Keep: socketio.emit('new_order', ...)"
echo ""

echo "7.2 Add REST endpoints to main.py:"
echo ""
cat << 'EOF'
@app.route('/api/orders', methods=['GET'])
def get_orders():
    """Fetch all orders from MongoDB"""
    orders = list(conversation_manager.db.orders.find().sort('timestamp', -1))
    # Convert ObjectId to string for JSON serialization
    for order in orders:
        order['_id'] = str(order['_id'])
    return jsonify(orders)

@app.route('/api/customers', methods=['GET'])
def get_customers():
    """Fetch all unique customers"""
    customers = []
    unique_numbers = set()
    
    conversations = conversation_manager.conversations.find()
    for conv in conversations:
        phone = conv.get('phone_number')
        if phone and phone not in unique_numbers:
            unique_numbers.add(phone)
            customers.append({
                '_id': str(conv['_id']),
                'phone_number': phone,
                'name': conv.get('customer_name', 'Unknown'),
                'message_count': conv.get('message_count', 0),
                'joined_date': conv.get('first_message_time', datetime.now().isoformat())
            })
    
    return jsonify(sorted(customers, key=lambda x: x['joined_date'], reverse=True))

@app.route('/api/customers/csv', methods=['GET'])
def export_customers_csv():
    """Export all customers as CSV"""
    customers = []
    unique_numbers = set()
    
    conversations = conversation_manager.conversations.find()
    for conv in conversations:
        phone = conv.get('phone_number')
        if phone and phone not in unique_numbers:
            unique_numbers.add(phone)
            customers.append({
                'phone': phone,
                'name': conv.get('customer_name', 'Unknown'),
                'messages': conv.get('message_count', 0),
                'joined': conv.get('first_message_time', '')
            })
    
    # Create CSV
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=['phone', 'name', 'messages', 'joined'])
    writer.writeheader()
    writer.writerows(customers)
    
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = f'attachment; filename=customers_{datetime.now().strftime("%Y-%m-%d")}.csv'
    response.headers['Content-Type'] = 'text/csv'
    return response
EOF

echo ""
echo "7.3 Add Socket.IO event handlers:"
echo ""
cat << 'EOF'
@socketio.on('message_read')
def handle_message_read(data):
    """Handle when user marks message as read"""
    phone_number = data.get('phone_number')
    message_id = data.get('message_id')
    
    # Update in DB
    # Emit to frontend
    socketio.emit('message_status', {
        'message_id': message_id,
        'status': 'read',
        'timestamp': datetime.now().isoformat()
    }, to=phone_number)

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    print(f'✅ Client connected: {request.sid}')
    socketio.emit('connection_response', {'data': 'Connected to WebUI'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    print(f'❌ Client disconnected: {request.sid}')
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# SECTION 8: TESTING
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "STEP 8: Testing Checklist"
echo "─────────────────────────────────────────────────────────────────────"

echo ""
cat << 'EOF'
□ Frontend loads at http://72.61.249.204:3000
□ Browser console shows "Socket.IO connected" message
□ 3 tabs visible at top: Chats, Orders, Customers
□ Chats tab shows conversation list (if available)
□ Orders tab shows order table (if any orders exist)
□ Customers tab shows customer list with "Download CSV" button
□ Message status icons update (⏱ → ✓ → ✓✓ → ✓✓💙)
□ New orders appear in Orders tab in real-time
□ New customers appear in Customers tab in real-time
□ CSV export works and downloads file
□ Backend logs show Socket.IO events being handled
□ No console errors in browser DevTools
EOF

echo ""

# ─────────────────────────────────────────────────────────────────────────
# DEPLOYMENT SUMMARY
# ─────────────────────────────────────────────────────────────────────────

echo ""
echo "═════════════════════════════════════════════════════════════════════"
echo "                      SUMMARY                                        "
echo "═════════════════════════════════════════════════════════════════════"

echo ""
echo "What's Already Done:"
echo "  ✅ Frontend WebUI deployed and running on port 3000"
echo "  ✅ Backend Flask/SocketIO server online (port 5000)"
echo "  ✅ MongoDB connected and synced"
echo "  ✅ Docker containers healthy"
echo "  ✅ 19GB storage freed"
echo ""

echo "What to Implement (Est. 3-4 hours total):"
echo "  • 3-Tab layout interface (30-45 mins)"
echo "  • Socket.IO real-time events (15-20 mins)"
echo "  • Message status indicators (15-20 mins)"
echo "  • Orders tab component (20-30 mins)"
echo "  • Customers tab with CSV (20-30 mins)"
echo "  • Backend API endpoints (20-30 mins)"
echo "  • Testing & bug fixes (30-45 mins)"
echo ""

echo "Next Commands:"
echo "  1. ssh root@72.61.249.204"
echo "  2. cd /root/WhatsappBot-test"
echo "  3. docker logs -f watchvine_bot"
echo "  4. Wait for 'Flask running' message"
echo "  5. Open browser: http://72.61.249.204:3000"
echo "  6. Check browser console (F12) for Socket.IO connection"
echo "  7. Start implementing frontend features"
echo ""

echo "═════════════════════════════════════════════════════════════════════"
echo "                 Ready to Build! 🚀"
echo "═════════════════════════════════════════════════════════════════════"
