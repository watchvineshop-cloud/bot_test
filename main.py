"""
WatchVine WhatsApp Bot - Clean Architecture with Vector Search
Main entry point for the watch e-commerce chatbot
"""

import os
import logging
import time
import requests
from concurrent.futures import ThreadPoolExecutor
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO
from datetime import datetime
import csv
import io
from pymongo import MongoClient
from dotenv import load_dotenv
import google.generativeai as genai

# Import custom modules
from agent_orchestrator import AgentOrchestrator, ConversationState
from backend_tool_classifier import BackendToolClassifier
from google_sheets_handler import GoogleSheetsHandler, MongoOrderStorage
from google_apps_script_handler import GoogleAppsScriptHandler
from gemini_vector_search import GeminiVectorSearch
from whatsapp_helper import send_whatsapp_message, send_whatsapp_media
from monitoring import BotMonitor

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURATION
# ============================================================================

GOOGLE_API_KEY = os.getenv("Google_api")
GOOGLE_MODEL = os.getenv("google_model", "gemini-2.5-flash")
# Local MongoDB for conversations
MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DB = os.getenv("MONGODB_DB", "watchvine_refined")

# Atlas MongoDB for products with vector search
MONGODB_ATLAS_URI = os.getenv("MONGODB_ATLAS_URI", MONGODB_URI)  # Fallback to local if not set
MONGODB_ATLAS_DB = os.getenv("MONGODB_ATLAS_DB", MONGODB_DB)

# WhatsApp Cloud API
WHATSAPP_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "watchvine_verify")
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))

# Store Configuration
STORE_WEBSITE_URL = os.getenv("STORE_WEBSITE_URL", "https://watchvine01.cartpe.in/")
STORE_CONTACT_NUMBER = os.getenv("STORE_CONTACT_NUMBER", "+91 90162 20667")

if not GOOGLE_API_KEY:
    logger.error("⚠️ Google_api not set! AI features will fail.")
    exit(1)

genai.configure(api_key=GOOGLE_API_KEY)
logger.info(f"✅ Using Google Model: {GOOGLE_MODEL}")

# ============================================================================
# MONGODB CONNECTION
# ============================================================================

class ConversationManager:
    """Manage user conversations and search context in MongoDB"""

    def __init__(self, mongodb_uri: str, db_name: str):
        # Configure MongoDB client with Stable API for Atlas
        from pymongo.server_api import ServerApi
        
        if 'mongodb+srv://' in mongodb_uri:
            self.client = MongoClient(
                mongodb_uri,
                server_api=ServerApi('1'),
                serverSelectionTimeoutMS=10000
            )
        else:
            self.client = MongoClient(mongodb_uri)
        self.db = self.client[db_name]
        self.conversations = self.db.conversations
        self.search_cache = self.db.search_cache
        self.processed_messages = self.db.processed_messages
        
        # Create indexes with error handling
        try:
            logger.info("📑 Creating MongoDB indexes...")
            self.conversations.create_index("phone_number")
            logger.info("  ✅ conversations.phone_number index created")
            self.search_cache.create_index("phone_number")
            logger.info("  ✅ search_cache.phone_number index created")
            self.search_cache.create_index("expires_at")
            logger.info("  ✅ search_cache.expires_at index created")
            self.processed_messages.create_index("message_id", unique=True)
            logger.info("  ✅ processed_messages.message_id index created")
            self.processed_messages.create_index("timestamp", expireAfterSeconds=86400)  # Auto-delete after 24h
            logger.info("  ✅ processed_messages.timestamp index created")
        except Exception as e:
            logger.warning(f"⚠️ Error creating indexes (may already exist): {e}")
        
        logger.info("✅ MongoDB connected")

    def get_conversation(self, phone_number: str, limit: int = 10):
        """Get conversation history"""
        try:
            messages = list(
                self.conversations.find({"phone_number": phone_number})
                .sort("timestamp", -1)
                .limit(limit)
            )
            messages.reverse()
            return [
                {"role": msg.get("role", "user"), "content": msg.get("content", "")}
                for msg in messages if msg.get("content")
            ]
        except Exception as e:
            logger.error(f"Error getting conversation: {e}")
            return []

    def save_message(self, phone_number: str, role: str, content: str, message_id: str = None, status: str = None):
        """Save message to history"""
        try:
            timestamp = datetime.now()
            doc = {
                "phone_number": phone_number,
                "role": role,
                "content": content,
                "timestamp": timestamp,
                "is_read": True if role == "assistant" else False
            }
            if message_id:
                doc["message_id"] = message_id
            if status:
                doc["status"] = status
                
            self.conversations.insert_one(doc)
            
            # Broadcast new message to Dashboard UI
            if 'socketio' in globals():
                try:
                    socketio.emit('new_message', {
                        "phone_number": phone_number,
                        "role": role,
                        "content": content,
                        "message_id": message_id,
                        "status": status,
                        "is_read": doc["is_read"],
                        "timestamp": timestamp.isoformat()
                    })
                except Exception as emit_err:
                    logger.error(f"Error emitting socket message: {emit_err}")
                    
        except Exception as e:
            logger.error(f"Error saving message: {e}")

    def get_search_context(self, phone_number: str):
        """Get cached search context"""
        try:
            return self.search_cache.find_one({"phone_number": phone_number})
        except Exception as e:
            logger.error(f"Error getting search context: {e}")
            return None

    def save_search_context(self, phone_number: str, query: str, products: list, sent_count: int = 0):
        """Save search context for pagination"""
        try:
            self.search_cache.update_one(
                {"phone_number": phone_number},
                {
                    "$set": {
                        "query": query,
                        "products": products,
                        "total_found": len(products),
                        "sent_count": sent_count,
                        "timestamp": datetime.now()
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"Error saving search context: {e}")

    def clear_search_context(self, phone_number: str):
        """Clear search context"""
        try:
            self.search_cache.delete_one({"phone_number": phone_number})
        except Exception as e:
            logger.error(f"Error clearing search context: {e}")
    
    def is_message_processed(self, message_id: str) -> bool:
        """Check if message was already processed — uses atomic upsert to prevent race conditions"""
        try:
            # Atomic: try to insert. If already exists, it's a duplicate.
            result = self.processed_messages.update_one(
                {"message_id": message_id},
                {"$setOnInsert": {
                    "message_id": message_id,
                    "timestamp": datetime.now()
                }},
                upsert=True
            )
            # If upserted_id exists, this is a NEW message (not processed before)
            # If upserted_id is None, the message already existed (duplicate)
            if result.upserted_id is not None:
                return False  # New message, not processed
            return True  # Duplicate, already processed
        except Exception as e:
            logger.error(f"Error checking processed message: {e}")
            return False
    
    def mark_message_processed(self, message_id: str, phone_number: str):
        """Mark message as processed (now handled by is_message_processed atomically)"""
        pass  # Deduplication is now handled atomically in is_message_processed
    
    def _ensure_dedup_indexes(self):
        """Create indexes for deduplication collection"""
        try:
            self.processed_messages.create_index("message_id", unique=True)
            # Auto-delete processed messages after 24 hours to save space
            self.processed_messages.create_index("timestamp", expireAfterSeconds=86400)
        except Exception as e:
            logger.error(f"Error creating dedup indexes: {e}")

# ============================================================================
# PRODUCT SEARCH WITH VECTOR EMBEDDINGS
# ============================================================================

class ProductSearchHandler:
    """Handle product search using vector embeddings"""
    
    def __init__(self, vector_search: GeminiVectorSearch):
        self.vector_search = vector_search
    
    def search_products(self, query: str, filters: dict = None, limit: int = 50):
        """Search products using vector embeddings and filters"""
        try:
            logger.info(f"🔍 Vector search: '{query}' with filters: {filters}")
            
            # Perform hybrid search (vector + filters)
            if filters:
                results = self.vector_search.hybrid_search(
                    query=query,
                    filters=filters,
                    limit=limit
                )
            else:
                results = self.vector_search.vector_search(
                    query=query,
                    limit=limit
                )
            
            logger.info(f"✅ Found {len(results)} products")
            return results
            
        except Exception as e:
            logger.error(f"❌ Search error: {e}")
            return []
    
    def format_product_message(self, product: dict) -> str:
        """Format product info for WhatsApp message"""
        name = product.get('name', 'Unknown')
        price = product.get('price', 'N/A')
        url = product.get('url', '')
        brand = product.get('brand', '')
        
        message = f"📦 {name}\n"
        if brand:
            message += f"🏷️ Brand: {brand}\n"
        message += f"💰 ₹{price}\n"
        if url:
            message += f"🔗 {url}"
        
        return message

# ============================================================================
# WHATSAPP MESSAGE HANDLER
# ============================================================================

def send_product_results(phone_number: str, products: list, query: str, start_index: int = 0, batch_size: int = 10):
    """Send product results to WhatsApp"""
    try:
        total_found = len(products)
        end_index = min(start_index + batch_size, total_found)
        products_to_send = products[start_index:end_index]
        
        # Send intro message
        intro_msg = f"""🎉 Found {total_found} watches for '{query}'!

Showing {len(products_to_send)} products ({start_index+1}-{end_index})...
📸 Sending images..."""
        
        send_whatsapp_message(phone_number, intro_msg)
        
        # Send products with images
        for product in products_to_send:
            image_urls = product.get('image_urls', [])
            if image_urls:
                caption = product_search_handler.format_product_message(product)
                send_whatsapp_media(phone_number, image_urls[0], caption)
            time.sleep(0.5)  # Rate limiting
        
        # Send Gujarati order instructions after products
        gujarati_msg = """તમે આ વસ્તુ બે રીતે ઓર્ડર કરી શકો છો:

1️⃣ અમદાવાદ-બોપાલ સ્થિત અમારા store પરથી સીધા આવીને લઈ શકો છો.

2️⃣ ઘરે બેઠા Open Box Cash on Delivery દ્વારા પણ મંગાવી શકો છો.

તમને કયો વિકલ્પ વધુ યોગ્ય લાગે છે? કૃપા કરીને જણાવશો."""
        
        send_whatsapp_message(phone_number, gujarati_msg)
        time.sleep(0.5)
        
        # Send completion message
        if end_index < total_found:
            completion_msg = f"""✅ Showing {end_index} of {total_found} products

📝 Type 'more' to see more watches
🔍 Or search with different keywords"""
        else:
            completion_msg = f"""✅ All {total_found} products shown!

🛒 Ready to order? Share product name
📞 Call us: {STORE_CONTACT_NUMBER}"""
        
        send_whatsapp_message(phone_number, completion_msg)
        
        return True, total_found, len(products_to_send)
        
    except Exception as e:
        logger.error(f"❌ Error sending products: {e}")
        return False, 0, 0

# ============================================================================
# FLASK APP & WEBHOOK
# ============================================================================

app = Flask(__name__, static_folder='frontend_new/dist', static_url_path='/')
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

@app.route('/')
def index():
    """Serve the React frontend"""
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    """Serve other static files"""
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    return send_from_directory(app.static_folder, 'index.html')

# Initialize components
logger.info("🚀 Initializing WatchVine Bot...")

# Use local MongoDB for conversations
try:
    conversation_manager = ConversationManager(MONGODB_URI, MONGODB_DB)
    logger.info("✅ ConversationManager initialized successfully")
except Exception as e:
    logger.error(f"🔴 FATAL: ConversationManager init failed: {e}")
    logger.error(f"   MongoDB URI: {MONGODB_URI}")
    logger.error(f"   This is likely a MongoDB connection issue")
    raise  # Re-raise to allow app to fail gracefully

# Use Atlas MongoDB for products with vector search
try:
    vector_search = GeminiVectorSearch(MONGODB_ATLAS_URI, GOOGLE_API_KEY, collection_name="products", db_name=MONGODB_ATLAS_DB)
    product_search_handler = ProductSearchHandler(vector_search)
    logger.info("✅ Vector search initialized")
except Exception as e:
    logger.warning(f"⚠️ Vector search failed: {e}")
    vector_search = None
    product_search_handler = None

backend_classifier = BackendToolClassifier()
orchestrator = AgentOrchestrator(conversation_manager)
try:
    bot_monitor = BotMonitor(MONGODB_URI, MONGODB_DB)
    logger.info("✅ BotMonitor initialized")
except Exception as e:
    logger.warning(f"⚠️ BotMonitor failed: {e}")
    bot_monitor = None

# Initialize order storage
GOOGLE_APPS_SCRIPT_URL = os.getenv("GOOGLE_APPS_SCRIPT_URL")
GOOGLE_APPS_SCRIPT_SECRET = os.getenv("GOOGLE_APPS_SCRIPT_SECRET")

if GOOGLE_APPS_SCRIPT_URL and GOOGLE_APPS_SCRIPT_SECRET:
    logger.info("🔧 Using Google Apps Script for order storage")
    order_storage = GoogleAppsScriptHandler(
        web_app_url=GOOGLE_APPS_SCRIPT_URL,
        secret_key=GOOGLE_APPS_SCRIPT_SECRET
    )
else:
    logger.info("🔧 Using MongoDB for order storage")
    order_storage = MongoOrderStorage(mongodb_uri=MONGODB_URI, db_name=MONGODB_DB)

logger.info("✅ Bot initialized successfully!")

# Message processing queue - prevents webhook timeout
message_queue = ThreadPoolExecutor(max_workers=MAX_WORKERS)
logger.info(f"✅ Message queue initialized with {MAX_WORKERS} workers")

# ============================================================================
# REST APIs FOR DASHBOARD UI
# ============================================================================

@app.route('/api/chats', methods=['GET'])
def api_get_chats():
    """List all unique users/chats for the new frontend schema"""
    try:
        pipeline = [
            {"$group": {
                "_id": "$phone_number",
                "last_message": {"$last": "$content"},
                "last_message_time": {"$max": "$timestamp"},
                "unread_count": {
                    "$sum": {"$cond": [{"$eq": ["$is_read", False]}, 1, 0]}
                }
            }},
            {"$sort": {"last_message_time": -1}}
        ]
        users = list(conversation_manager.conversations.aggregate(pipeline))
        result = []
        for u in users:
            phone = u['_id']
            # Map existing DB structure to new frontend Chat object
            result.append({
                "id": phone,
                "name": phone, # Use phone as name for now, or look up in a contacts collection if added
                "phone": phone,
                "lastMessage": u.get('last_message', ''),
                "lastMessageTime": u['last_message_time'].isoformat() if u['last_message_time'] else None,
                "unreadCount": u.get('unread_count', 0),
                "avatarUrl": None,
                "isOnline": False, # Mock value for now
                "status": "Hey there! I am using WhatsApp."
            })
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error fetching chats: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/chats/<chatId>/messages', methods=['GET'])
def api_get_chat_history(chatId):
    """Get chat history for a specific chatId (phone_number)"""
    try:
        limit = int(request.args.get('limit', 100))
        messages = list(conversation_manager.conversations.find({"phone_number": chatId}).sort("timestamp", 1).limit(limit))
        
        result = []
        for msg in messages:
            # Map to new frontend Message object
            result.append({
                "id": msg.get("message_id") or str(msg["_id"]),
                "chatId": chatId,
                "body": msg.get("content", ""),
                "fromMe": True if msg.get("role") == "assistant" else False,
                "timestamp": msg.get("timestamp").isoformat() if msg.get("timestamp") else None,
                "status": msg.get("status", "read"),
                "mediaUrl": None, # Handle media in relevant endpoints
                "mediaType": None
            })
            
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error fetching chat history: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/chats/<chatId>/send', methods=['POST'])
def api_send_message(chatId):
    """Send manual message via WhatsApp API and return the Message object"""
    try:
        data = request.json
        body = data.get('body') or data.get('message')
        if not body:
            return jsonify({"error": "Message body is required"}), 400
            
        # Send message
        from whatsapp_helper import send_whatsapp_message
        msg_id = send_whatsapp_message(chatId, body)
        
        if msg_id:
            # Save to conversation history
            timestamp = datetime.now()
            conversation_manager.save_message(chatId, "assistant", body, message_id=msg_id)
            
            # Return new Message object
            return jsonify({
                "id": msg_id,
                "chatId": chatId,
                "body": body,
                "fromMe": True,
                "timestamp": timestamp.isoformat(),
                "status": "sent",
                "mediaUrl": None,
                "mediaType": None
            }), 200
        else:
            return jsonify({"error": "Failed to send WhatsApp message"}), 500
            
    except Exception as e:
        logger.error(f"Error sending message via API: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/chats/<chatId>/send_media', methods=['POST'])
def api_send_media(chatId):
    """Send manual media via WhatsApp API and return the Message object"""
    try:
        caption = request.form.get('caption', '')
        
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Determine media type
        content_type = file.content_type or ''
        if content_type.startswith('image'):
            media_type = 'image'
        elif content_type.startswith('video'):
            media_type = 'video'
        else:
            media_type = 'document'
        
        # In a real app, you'd upload this file to a public URL or WhatsApp media ID
        # For now, we'll try to get the media ID
        from whatsapp_helper import upload_whatsapp_media, send_whatsapp_media_by_id
        media_id = upload_whatsapp_media(file, content_type)
        
        if not media_id:
            return jsonify({"error": "Failed to upload media to WhatsApp"}), 500
        
        msg_id = send_whatsapp_media_by_id(chatId, media_id, caption, media_type)
        content = f"[{media_type.upper()}] (sent file)\n{caption}".strip()
        
        if msg_id:
            timestamp = datetime.now()
            conversation_manager.save_message(chatId, "assistant", content, message_id=msg_id)
            
            return jsonify({
                "id": msg_id,
                "chatId": chatId,
                "body": content,
                "fromMe": True,
                "timestamp": timestamp.isoformat(),
                "status": "sent",
                "mediaUrl": None, # If you had a persistent URL, you'd put it here
                "mediaType": media_type if media_type in ['image', 'video'] else None
            }), 200
        else:
            return jsonify({"error": "Failed to send WhatsApp media"}), 500
            
    except Exception as e:
        logger.error(f"Error sending media via API: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/chats/<chatId>/read', methods=['POST'])
def api_mark_chat_read(chatId):
    """Mark all messages from a specific user as read"""
    try:
        result = conversation_manager.conversations.update_many(
            {"phone_number": chatId, "is_read": False},
            {"$set": {"is_read": True}}
        )
        
        if 'socketio' in globals():
            socketio.emit('chat_read', {
                "chatId": chatId
            })
            
        return jsonify({"modified_count": result.modified_count}), 200
    except Exception as e:
        logger.error(f"Error marking chat as read: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orders', methods=['GET'])
def api_get_orders():
    """Fetch recent orders for the dashboard"""
    try:
        limit = int(request.args.get('limit', 100))
        orders_cursor = conversation_manager.db.orders.find().sort("timestamp", -1).limit(limit)
        result = []
        for o in orders_cursor:
            # Map to frontend Order object
            result.append({
                "id": o.get("order_id") or str(o["_id"]),
                "customerName": o.get("customer_name", "Unknown"),
                "customerPhone": o.get("phone_number", ""),
                "items": [o.get("product_name", "Unknown")],
                "total": 0.0, # Add price if available
                "status": o.get("status", "Pending"),
                "createdAt": o.get("timestamp"),
                "updatedAt": o.get("timestamp")
            })
            
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error fetching orders: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/customers', methods=['GET'])
def api_get_customers():
    """Fetch unique customers with export support"""
    try:
        export_csv = request.args.get('export') == 'csv'
        
        # Aggregate unique customers from orders collection
        pipeline = [
            {"$match": {"customer_name": {"$exists": True, "$ne": ""}}},
            {"$group": {
                "_id": "$phone_number",
                "name": {"$first": "$customer_name"},
                "last_order_date": {"$max": "$timestamp"},
                "total_orders": {"$sum": 1},
                "email": {"$first": "$email"},
                "address": {"$first": "$address"}
            }},
            {"$sort": {"last_order_date": -1}}
        ]
        
        customers = list(conversation_manager.db.orders.aggregate(pipeline))
        result = []
        for c in customers:
            # Map to new Customer object
            result.append({
                "id": c['_id'],
                "name": c.get('name', ''),
                "phone": c['_id'],
                "email": c.get('email', 'N/A'),
                "totalOrders": c.get('total_orders', 0),
                "totalSpent": 0.0, # Calculate if total is tracked
                "lastOrderDate": c.get('last_order_date').isoformat() if c.get('last_order_date') else None,
                "joinedDate": datetime.now().isoformat() # Mock joined date
            })
            
        if export_csv:
            si = io.StringIO()
            writer = csv.DictWriter(si, fieldnames=["id", "name", "phone", "email", "totalOrders", "totalSpent", "lastOrderDate", "joinedDate"])
            writer.writeheader()
            writer.writerows(result)
            output = si.getvalue()
            
            from flask import Response
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-disposition": "attachment; filename=customers.csv"}
            )
            
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error fetching customers: {e}")
        return jsonify({"error": str(e)}), 500

# ============================================================================
# WEBHOOK HANDLERS
# ============================================================================

@app.route('/api/healthz', methods=['GET'])
@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint serving both old and new requirements"""
    return jsonify({"status": "ok"}), 200

@app.route('/api/profile/upload', methods=['POST'])
def api_upload_profile_picture():
    """Upload a new profile picture for the business user"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # For now, we'll just mock a success and return a placeholder URI or base64 
        # In a real app, you'd save to disk or cloud storage
        import base64
        file_bytes = file.read()
        encoded = base64.b64encode(file_bytes).decode('utf-8')
        avatar_url = f"data:{file.content_type};base64,{encoded}"
        
        return jsonify({
            "success": True, 
            "avatarUrl": avatar_url
        }), 200
    except Exception as e:
        logger.error(f"Error uploading profile picture: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/stats', methods=['GET'])
def stats():
    """Get real-time statistics"""
    try:
        all_stats = bot_monitor.get_all_stats()
        return jsonify(all_stats), 200
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/dashboard', methods=['GET'])
def dashboard():
    """Simple monitoring dashboard"""
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>WatchVine Bot Monitor</title>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #0f172a; color: #e2e8f0; padding: 20px; }
            .container { max-width: 1400px; margin: 0 auto; }
            h1 { color: #38bdf8; margin-bottom: 10px; font-size: 2em; }
            .subtitle { color: #94a3b8; margin-bottom: 30px; }
            .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-bottom: 30px; }
            .card { background: #1e293b; border-radius: 12px; padding: 24px; border: 1px solid #334155; }
            .card h2 { color: #38bdf8; margin-bottom: 16px; font-size: 1.2em; }
            .stat { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid #334155; }
            .stat:last-child { border-bottom: none; }
            .stat-label { color: #94a3b8; font-size: 0.95em; }
            .stat-value { color: #38bdf8; font-weight: bold; font-size: 1.3em; }
            .badge { display: inline-block; padding: 4px 12px; border-radius: 12px; font-size: 0.85em; font-weight: 600; }
            .badge-success { background: #065f46; color: #10b981; }
            .badge-warning { background: #92400e; color: #fbbf24; }
            .badge-info { background: #1e3a8a; color: #60a5fa; }
            .progress { background: #334155; height: 8px; border-radius: 4px; overflow: hidden; margin-top: 8px; }
            .progress-bar { background: linear-gradient(90deg, #38bdf8, #06b6d4); height: 100%; transition: width 0.3s; }
            .refresh-btn { background: #38bdf8; color: #0f172a; border: none; padding: 12px 24px; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 1em; margin-bottom: 20px; }
            .refresh-btn:hover { background: #0ea5e9; }
            .timestamp { color: #64748b; font-size: 0.85em; margin-top: 20px; text-align: center; }
            @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }
            .loading { animation: pulse 1.5s ease-in-out infinite; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>⌚ WatchVine Bot Monitor</h1>
            <p class="subtitle">Real-time monitoring dashboard</p>
            
            <button class="refresh-btn" onclick="loadStats()">🔄 Refresh Data</button>
            
            <div id="dashboard" class="loading">Loading...</div>
            <div class="timestamp" id="timestamp"></div>
        </div>
        
        <script>
            function formatNumber(num) {
                return num.toLocaleString();
            }
            
            function loadStats() {
                document.getElementById('dashboard').classList.add('loading');
                fetch('/stats')
                    .then(response => response.json())
                    .then(data => {
                        renderDashboard(data);
                        document.getElementById('dashboard').classList.remove('loading');
                        document.getElementById('timestamp').textContent = 'Last updated: ' + new Date().toLocaleString();
                    })
                    .catch(error => {
                        document.getElementById('dashboard').innerHTML = '<div class="card"><p style="color: #ef4444;">Error loading data: ' + error.message + '</p></div>';
                        document.getElementById('dashboard').classList.remove('loading');
                    });
            }
            
            function renderDashboard(data) {
                const products = data.products;
                const conversations = data.conversations;
                const searches = data.searches;
                const system = data.system;
                
                const html = `
                    <div class="grid">
                        <div class="card">
                            <h2>📦 Products</h2>
                            <div class="stat">
                                <span class="stat-label">Total Products</span>
                                <span class="stat-value">${formatNumber(products.total_products)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Men's Watches</span>
                                <span class="stat-value">${formatNumber(products.mens_watches)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Women's Watches</span>
                                <span class="stat-value">${formatNumber(products.womens_watches)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Enhanced</span>
                                <span class="stat-value">${products.enhancement_percentage}%</span>
                            </div>
                            <div class="progress">
                                <div class="progress-bar" style="width: ${products.enhancement_percentage}%"></div>
                            </div>
                            <div class="stat">
                                <span class="stat-label">AI Analyzed</span>
                                <span class="stat-value">${products.ai_analysis_percentage}%</span>
                            </div>
                            <div class="progress">
                                <div class="progress-bar" style="width: ${products.ai_analysis_percentage}%"></div>
                            </div>
                        </div>
                        
                        <div class="card">
                            <h2>💬 Conversations</h2>
                            <div class="stat">
                                <span class="stat-label">Total Messages</span>
                                <span class="stat-value">${formatNumber(conversations.total_conversations)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Last 24 Hours</span>
                                <span class="stat-value">${formatNumber(conversations.recent_conversations_24h)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Unique Users</span>
                                <span class="stat-value">${formatNumber(conversations.unique_users)}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Active Users (24h)</span>
                                <span class="stat-value">${formatNumber(conversations.recent_users_24h)}</span>
                            </div>
                        </div>
                        
                        <div class="card">
                            <h2>🔍 Searches</h2>
                            <div class="stat">
                                <span class="stat-label">Total Searches</span>
                                <span class="stat-value">${formatNumber(searches.total_searches)}</span>
                            </div>
                            ${searches.recent_searches.slice(0, 5).map(s => `
                                <div class="stat">
                                    <span class="stat-label">${s.query || 'Unknown'}</span>
                                    <span class="badge badge-info">${s.products_found} found</span>
                                </div>
                            `).join('')}
                        </div>
                        
                        <div class="card">
                            <h2>🏷️ Top Brands</h2>
                            ${products.top_brands.slice(0, 8).map(b => `
                                <div class="stat">
                                    <span class="stat-label">${b.brand || 'Unknown'}</span>
                                    <span class="stat-value">${formatNumber(b.count)}</span>
                                </div>
                            `).join('')}
                        </div>
                        
                        <div class="card">
                            <h2>💰 Price Ranges</h2>
                            ${products.price_ranges.map(p => `
                                <div class="stat">
                                    <span class="stat-label">${p.range || 'Unknown'}</span>
                                    <span class="stat-value">${formatNumber(p.count)}</span>
                                </div>
                            `).join('')}
                        </div>
                        
                        <div class="card">
                            <h2>🔧 System Health</h2>
                            <div class="stat">
                                <span class="stat-label">MongoDB</span>
                                <span class="badge ${system.mongodb_status === 'connected' ? 'badge-success' : 'badge-warning'}">${system.mongodb_status}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Status</span>
                                <span class="badge ${system.system_status === 'healthy' ? 'badge-success' : 'badge-warning'}">${system.system_status}</span>
                            </div>
                            <div class="stat">
                                <span class="stat-label">Needs Enhancement</span>
                                <span class="stat-value">${formatNumber(system.products_needing_enhancement)}</span>
                            </div>
                        </div>
                    </div>
                `;
                
                document.getElementById('dashboard').innerHTML = html;
            }
            
            // Load stats on page load
            loadStats();
            
            // Auto-refresh every 30 seconds
            setInterval(loadStats, 30000);
        </script>
    </body>
    </html>
    """
    return html

@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    """Handle WhatsApp Cloud API webhook verification (GET) and incoming messages (POST)."""
    
    # GET = Meta webhook verification
    if request.method == 'GET':
        mode = request.args.get('hub.mode')
        token = request.args.get('hub.verify_token')
        challenge = request.args.get('hub.challenge')
        
        if mode == 'subscribe' and token == WHATSAPP_VERIFY_TOKEN:
            logger.info("✅ Webhook verified successfully")
            return challenge, 200, {'Content-Type': 'text/plain'}
        else:
            logger.warning(f"⚠️ Webhook verification failed: mode={mode}, token={token}")
            return "Forbidden", 403
    
    # POST = Incoming WhatsApp messages
    """Handle incoming WhatsApp messages via Cloud API.
    
    Immediately returns 200 OK and processes message in background thread.
    """
    try:
        data = request.json
        
        # WhatsApp Cloud API sends data in entry[].changes[].value
        entries = data.get('entry', [])
        if not entries:
            return jsonify({"status": "ignored"}), 200
        
        for entry in entries:
            for change in entry.get('changes', []):
                value = change.get('value', {})
                logger.info(f"📊 Webhook Payloads: {value}")
                
                # Process message status updates (e.g., delivered, read)
                if 'statuses' in value:
                    for status_update in value.get('statuses', []):
                        msg_id = status_update.get('id')
                        status = status_update.get('status') # 'sent', 'delivered', 'read'
                        recipient_id = status_update.get('recipient_id')
                        timestamp_str = status_update.get('timestamp')
                        if msg_id and status:
                            if 'socketio' in globals():
                                socketio.emit('message_status', {
                                    "message_id": msg_id,
                                    "status": status,
                                    "phone_number": recipient_id,
                                    "timestamp": timestamp_str
                                })
                            
                            # Update status in DB
                            conversation_manager.conversations.update_one(
                                {"message_id": msg_id},
                                {"$set": {"status": status}}
                            )
                
                # Only process incoming messages if present
                if 'messages' not in value:
                    continue
                
                messages = value.get('messages', [])
                
                for msg in messages:
                    phone_number = msg.get('from', '')
                    message_id = msg.get('id', '')
                    msg_type = msg.get('type', '')
                    
                    if not phone_number or not message_id:
                        continue
                    
                    # Deduplication check
                    if conversation_manager.is_message_processed(message_id):
                        logger.info(f"⏭️ Skipping already processed message: {message_id}")
                        continue
                    
                    # Mark as processed immediately to prevent duplicates
                    conversation_manager.mark_message_processed(message_id, phone_number)
                    
                    # Extract message content based on type
                    message_text = None
                    image_data = None
                    
                    if msg_type == 'text':
                        message_text = msg.get('text', {}).get('body', '')
                    elif msg_type == 'image':
                        image_data = msg.get('image', {})
                    else:
                        logger.info(f"📎 Unsupported message type '{msg_type}' from {phone_number}")
                        continue
                    
                    # Submit to background queue — return 200 immediately
                    if message_text:
                        message_queue.submit(
                            process_text_message, phone_number, message_text, message_id
                        )
                    elif image_data:
                        message_queue.submit(
                            process_image_message, phone_number, image_data, message_id
                        )
        
        return jsonify({"status": "ok"}), 200
        
    except Exception as e:
        logger.error(f"❌ Webhook error: {e}", exc_info=True)
        # Still return 200 to prevent WhatsApp from retrying
        return jsonify({"status": "error"}), 200

# ============================================================================
# BACKGROUND MESSAGE PROCESSING (runs in ThreadPoolExecutor)
# ============================================================================

def process_text_message(phone_number: str, conversation: str, message_id: str):
    """Process a text message in a background thread."""
    try:
        logger.info(f"📩 Processing message from {phone_number}: {conversation[:50]}...")
        
        # Save user message
        conversation_manager.save_message(phone_number, "user", conversation)
        
        # Get conversation history
        history = conversation_manager.get_conversation(phone_number, limit=10)
        
        # Check if user is in the middle of order collection
        user_state = orchestrator.get_user_state(phone_number)
        
        if user_state.name == 'COLLECTING_DETAILS' or user_state.name == 'AWAITING_FINAL_CONFIRMATION':
            _handle_order_collection(phone_number, conversation, user_state)
            return
        
        # Classify intent using backend AI
        classification = backend_classifier.analyze_and_classify(history, conversation, phone_number)
        tool = classification.get('tool', 'ai_chat')
        
        logger.info(f"🔧 Classified as: {tool}")
        
        # Handle based on tool classification
        if tool == 'find_product' or tool == 'text_product_search':
            _handle_product_search(phone_number, conversation, classification)
        
        elif tool == 'show_more':
            _handle_show_more(phone_number)
        
        elif tool == 'greeting':
            _handle_greeting(phone_number)
        
        elif tool == 'save_data_to_google_sheet':
            _handle_save_order(phone_number, classification)
        
        else:
            # Default AI chat
            response = orchestrator.handle_general_chat(phone_number, conversation, history)
            msg_id = send_whatsapp_message(phone_number, response)
            conversation_manager.save_message(phone_number, "assistant", response, message_id=msg_id)
        
    except Exception as e:
        logger.error(f"❌ Error processing text message from {phone_number}: {e}", exc_info=True)
        try:
            send_whatsapp_message(phone_number, "માફ કરશો, સમસ્યા આવી.\n\nSorry, something went wrong. Please try again.")
        except Exception:
            pass


def process_image_message(phone_number: str, image_data: dict, message_id: str):
    """Process an image message in a background thread.
    
    WhatsApp Cloud API provides image as a media ID, which we need to download.
    """
    try:
        logger.info(f"📸 Processing image from {phone_number}")
        
        media_id = image_data.get('id')
        if not media_id:
            logger.error("No media ID in image data")
            send_whatsapp_message(phone_number, "માફ કરશો, તસવીર પ્રોસેસ કરવામાં સમસ્યા છે.\n\nSorry, couldn't process the image.")
            return
        
        # Step 1: Get the media URL from WhatsApp
        from whatsapp_helper import WHATSAPP_ACCESS_TOKEN, WHATSAPP_API_VERSION
        media_url_response = requests.get(
            f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/{media_id}",
            headers={"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"},
            timeout=10
        )
        
        if media_url_response.status_code != 200:
            logger.error(f"Failed to get media URL: {media_url_response.text}")
            send_whatsapp_message(phone_number, "We will connect you soon for giving information regarding provided image.\n\n Thank you, WatchVine Team.")
            return
        
        download_url = media_url_response.json().get('url')
        
        # Step 2: Download the actual image
        image_response = requests.get(
            download_url,
            headers={"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"},
            timeout=30
        )
        
        if image_response.status_code != 200:
            logger.error(f"Failed to download media: {image_response.status_code}")
            send_whatsapp_message(phone_number, "We will connect you soon for giving information regarding provided image.\n\n Thank you, WatchVine Team.")
            return
        
        image_bytes = image_response.content
        logger.info(f"📥 Downloaded image: {len(image_bytes)} bytes")
        
        # Step 3: Process and send to image identifier
        import io
        from PIL import Image
        
        image_bytes_io = io.BytesIO(image_bytes)
        img = Image.open(image_bytes_io)
        
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        output_bytes = io.BytesIO()
        img.save(output_bytes, format='JPEG', quality=95)
        output_bytes.seek(0)
        
        logger.info(f"✅ Image processed: {img.size}, mode: {img.mode}")
        
        # Call image identifier service
        image_identifier_url = "http://watchvine_image_identifier:8002/search"
        files = {'file': ('watch_image.jpg', output_bytes, 'image/jpeg')}
        
        logger.info("📤 Sending image to identifier service...")
        response = requests.post(image_identifier_url, files=files, timeout=30)
        
        logger.info(f"📊 Image identifier response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"✅ Image identification result: {result.get('status')}")
            
            if result.get('status') == 'exact_match':
                product_name = result.get('product_name')
                product_url = result.get('product_url')
                price = result.get('price', 'N/A')
                
                msg = f"""✅ આ ઘડિયાળ મળી ગઈ! / Watch Found!

📦 {product_name}
💰 Price: ₹{price}
🔗 {product_url}

શું તમે આ ઓર્ડર કરવા માંગો છો?
Would you like to order this?"""
                send_whatsapp_message(phone_number, msg)
            
            elif result.get('status') in ['similar_matches', 'match_found']:
                top_5 = result.get('top_5_results', []) or result.get('matches', [])
                
                if top_5:
                    products = [{
                        'name': m.get('product_name'),
                        'url': m.get('product_url'),
                        'price': m.get('price', 'N/A'),
                        'image_urls': [m.get('image_url', '')],
                        'similarity': m.get('similarity_score', m.get('similarity', 0))
                    } for m in top_5]
                    
                    success, total, sent = send_product_results(phone_number, products, "image search", start_index=0, batch_size=10)
                    if success:
                        conversation_manager.save_search_context(phone_number, "image search", products, sent_count=sent)
                else:
                    send_whatsapp_message(phone_number, "😔 આ તસવીર માટે કોઈ મેચિંગ ઘડિયાળ મળી નથી.\n\nSorry, no matching watches found for this image. Try searching by brand name!")
            else:
                send_whatsapp_message(phone_number, "😔 આ તસવીર માટે કોઈ મેચિંગ ઘડિયાળ મળી નથી.\n\nSorry, no matching watches found for this image. Try searching by brand name!")
        else:
            logger.error(f"Image identifier error: {response.status_code} - {response.text}")
            send_whatsapp_message(phone_number, "We will connect you soon for giving information regarding provided image.\n\n Thank you, WatchVine Team.")
    
    except Exception as e:
        logger.error(f"❌ Error processing image from {phone_number}: {e}", exc_info=True)
        try:
            send_whatsapp_message(phone_number, "We will connect you soon for giving information regarding provided image.\n\n Thank you, WatchVine Team.")
        except Exception:
            pass


# ============================================================================
# HANDLER HELPERS (called from background threads)
# ============================================================================

def _handle_order_collection(phone_number: str, conversation: str, user_state):
    """Handle order detail collection flow."""
    logger.info(f"📝 User in order collection state: {user_state.value}")
    user_order = orchestrator.get_order_data(phone_number)
    
    if user_state.name == 'AWAITING_FINAL_CONFIRMATION':
        if any(word in conversation.lower() for word in ['yes', 'confirm', 'ha', 'haan', 'ok', 'correct']):
            try:
                user_order.order_id = orchestrator._generate_order_id(phone_number)
                user_order.timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                order_storage.save_order(user_order.to_dict())
                
                response = f"""✅ ઓર્ડર કન્ફર્મ થયો! / Order Confirmed!

🎉 Order ID: {user_order.order_id}

અમે તમને જલદી સંપર્ક કરીશું.
We will contact you soon!

આભાર! Thank you for shopping with WatchVine! 🛒"""
                # Do not send via whatsapp per user request: removing message so backend focuses on WebUI
                # send_whatsapp_message(phone_number, response)
                logger.info(f"Order {user_order.order_id} placed. WhatsApp message suppressed per requirements. Showing on frontend instead.")
                if 'socketio' in globals():
                    socketio.emit('new_order', user_order.to_dict())
                
                orchestrator.clear_user_data(phone_number)
                orchestrator.set_user_state(phone_number, orchestrator.ConversationState.ORDER_PLACED)
            except Exception as e:
                logger.error(f"Error saving order: {e}")
                send_whatsapp_message(phone_number, "માફ કરશો, ઓર્ડર સેવ કરવામાં સમસ્યા આવી.\n\nSorry, there was an issue saving your order. Please try again.")
        else:
            send_whatsapp_message(phone_number, "કૃપા કરીને સુધારેલી વિગતો આપો.\n\nPlease provide the corrected details.")
        return
    
    if not user_order.customer_name:
        user_order.customer_name = conversation.strip()
        logger.info(f"✅ Name collected: {user_order.customer_name}")
        send_whatsapp_message(phone_number, "તમારું સરનામું શું છે?\n\nPlease provide your delivery address.")
    elif not user_order.address:
        user_order.address = conversation.strip()
        logger.info(f"✅ Address collected: {user_order.address}")
        orchestrator.set_user_state(phone_number, orchestrator.ConversationState.AWAITING_FINAL_CONFIRMATION)
        
        summary = f"""✅ તમારા ઓર્ડરની વિગતો / Your Order Details:

📦 Product: {user_order.product_name or 'N/A'}
👤 Name: {user_order.customer_name}
📱 Phone: {user_order.phone_number}
📍 Address: {user_order.address}

શું તમે આ ઓર્ડર કન્ફર્મ કરવા માંગો છો?
Do you want to confirm this order?

Type "yes" to confirm or provide corrections."""
        msg_id = send_whatsapp_message(phone_number, summary)
        conversation_manager.save_message(phone_number, "assistant", summary, message_id=msg_id)


def _handle_product_search(phone_number: str, conversation: str, classification: dict):
    """Handle product search requests."""
    keyword = classification.get('keyword', '')
    category_key = classification.get('category_key')
    min_price = classification.get('min_price')
    max_price = classification.get('max_price')
    belt_type = classification.get('belt_type')
    colors = classification.get('colors')
    
    query = keyword if keyword else conversation
    filters = {}
    
    if category_key:
        filters['category_key'] = category_key
    if min_price:
        filters['min_price'] = float(min_price)
    if max_price:
        filters['max_price'] = float(max_price)
    if belt_type:
        filters['belt_type'] = belt_type
    if colors:
        filters['colors'] = colors
    
    conversation_manager.clear_search_context(phone_number)
    
    logger.info(f"🔍 Searching: query='{query}', filters={filters}")
    products = product_search_handler.search_products(query, filters, limit=50)
    
    if products:
        success, total, sent = send_product_results(phone_number, products, query, start_index=0, batch_size=10)
        if success:
            conversation_manager.save_search_context(phone_number, query, products, sent_count=sent)
            conversation_manager.save_message(phone_number, "assistant", f"Found {total} products for '{query}'")
    else:
        error_msg = f"😔 Sorry, no products found for '{query}'. Try different keywords!"
        send_whatsapp_message(phone_number, error_msg)
        conversation_manager.save_message(phone_number, "assistant", error_msg)


def _handle_show_more(phone_number: str):
    """Handle pagination ('show more') requests."""
    search_ctx = conversation_manager.get_search_context(phone_number)
    
    if search_ctx:
        products = search_ctx.get('products', [])
        query = search_ctx.get('query', '')
        sent_count = search_ctx.get('sent_count', 0)
        total_found = search_ctx.get('total_found', 0)
        
        if sent_count < total_found:
            success, total, sent = send_product_results(phone_number, products, query, start_index=sent_count, batch_size=10)
            if success:
                conversation_manager.save_search_context(phone_number, query, products, sent_count=sent_count + sent)
        else:
            send_whatsapp_message(phone_number, f"✅ You've seen all {total_found} products!")
    else:
        send_whatsapp_message(phone_number, "🔍 No active search. Please search for watches first!")


def _handle_greeting(phone_number: str):
    """Handle greeting messages."""
    greeting_message = """હેલો સર, Watchvine માં આપનું સ્વાગત છે! 🎉

સર, આપને શું જરૂરિયાત છે?

અમારી પાસે Fossil, Tissot, Armani, Tommy, Omega, Hublot, MK, Cartier, Tag Heuer, Rolex, Rado, AP અને Patek Philippe ઉપલબ્ધ છે.

કઈ કંપનીની જોઈએ છે તે કહેશો તો હું ફોટો મોકલું આપું."""
    
    send_whatsapp_message(phone_number, greeting_message)
    conversation_manager.save_message(phone_number, "assistant", greeting_message)


def _handle_save_order(phone_number: str, classification: dict):
    """Handle saving order to Google Sheets."""
    logger.info("📋 Backend AI triggered: save_data_to_google_sheet")
    order_data = classification.get('data', {})
    
    if not order_data:
        logger.error("❌ No order data provided by backend AI")
        send_whatsapp_message(phone_number, "માફ કરશો, ઓર્ડર ડેટા મળ્યો નહીં. કૃપા કરીને ફરીથી પ્રયાસ કરો.\n\nSorry, order data not found. Please try again.")
        return
    
    logger.info(f"📦 Order data received: {order_data}")
    order_id = f"WV{datetime.now().strftime('%d%m%Y%H%M')}"
    
    order_payload = {
        'order_id': order_id,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'customer_name': order_data.get('name', ''),
        'phone_number': order_data.get('phone', '') or order_data.get('contact', ''),
        'email': 'N/A',
        'address': f"{order_data.get('address', '')}, {order_data.get('area', '')}, Near: {order_data.get('near', '')}, {order_data.get('city', '')}, {order_data.get('state', '')}, {order_data.get('pincode', '')}",
        'product_name': order_data.get('product_name', ''),
        'product_url': order_data.get('product_url', ''),
        'quantity': order_data.get('quantity', 1),
        'status': 'Pending',
        'notes': f"Receiver: {order_data.get('to', 'N/A')}"
    }
    
    logger.info(f"💾 Saving order to Google Sheets: {order_id}")
    
    try:
        gas_handler = GoogleAppsScriptHandler()
        success = gas_handler.save_order(order_payload)
        
        # Save order locally to DB for the dashboard
        try:
            conversation_manager.db.orders.insert_one(order_payload)
            logger.info("💾 Order saved locally to MongoDB for dashboard")
        except Exception as e:
            logger.error(f"Failed to save order locally: {e}")
            
        if success:
            logger.info(f"✅ Order saved successfully: {order_id}")
            
            # WhatsApp confirmation disabled per requirements to prefer WebUI
            logger.info(f"Order confirmation message suppressed per new architecture")
            
            if 'socketio' in globals():
                socketio.emit('new_order', order_payload)
            
            logger.info(f"🔔 Admin notification skipped as per new architecture")
        else:
            logger.error("❌ Failed to save order to Google Sheets")
            send_whatsapp_message(phone_number, "માફ કરશો, ઓર્ડર સેવ કરવામાં સમસ્યા આવી.\n\nSorry, there was an issue saving your order. Please try again.")
    except Exception as e:
        logger.error(f"❌ Error saving order: {e}", exc_info=True)
        send_whatsapp_message(phone_number, "માફ કરશો, ઓર્ડર સેવ કરવામાં સમસ્યા આવી.\n\nSorry, there was an issue saving your order. Please try again.")

# ============================================================================
# STARTUP
# ============================================================================

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    logger.info(f"🚀 Starting Flask app with SocketIO on port {port}")
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
