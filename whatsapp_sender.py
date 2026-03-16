"""
WhatsApp Product Sender - Single File Solution
Send product images directly to WhatsApp based on user queries
Uses Official WhatsApp Cloud API via whatsapp_helper.
"""

import requests
from typing import Dict, List
import os
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

# Load environment variables
load_dotenv()

# Import WhatsApp Cloud API functions from helper
from whatsapp_helper import send_whatsapp_message, send_whatsapp_media

# =====================================================
# CONFIGURATION
# =====================================================

# Local Product Search API
SEARCH_API_URL = os.getenv("TEXT_SEARCH_API_URL", "http://text_search_api:8001")

# =====================================================
# CORE FUNCTIONS
# =====================================================

def search_products(query: str, max_results: int = 5) -> Dict:
    """Search products in database and get images."""
    try:
        response = requests.post(
            f"{SEARCH_API_URL}/search/images-list",
            json={"query": query, "max_results": max_results},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            return {"status": "error", "products": []}
    
    except Exception as e:
        print(f"❌ Search error: {e}")
        return {"status": "error", "products": []}


def send_single_product_images(phone_number: str, product: Dict, product_idx: int, total_products: int) -> Dict:
    """Send all images for a single product."""
    product_name = product['product_name']
    price = product['price']
    image_urls = product.get('image_urls', [])
    
    if not image_urls:
        return {
            "product_name": product_name,
            "success": False,
            "images_sent": 0,
            "total_images": 0
        }
    
    print(f"[{product_idx}/{total_products}] 📦 {product_name}")
    print(f"              💰 ₹{price}")
    print(f"              📸 Sending {len(image_urls)} images...")
    
    # Send all images for this product
    success_count = 0
    
    for img_idx, img_url in enumerate(image_urls, 1):
        # Only add caption to first image
        caption = f"📦 {product_name}\n💰 ₹{price}\n📸 Image {img_idx}/{len(image_urls)}" if img_idx == 1 else f"📸 {img_idx}/{len(image_urls)}"
        result = send_whatsapp_media(phone_number, img_url, caption)
        if result:
            success_count += 1
        time.sleep(0.5)  # Rate limiting for WhatsApp API
    
    print(f"              ✅ Sent {success_count}/{len(image_urls)} images\n")
    
    return {
        "product_name": product_name,
        "success": success_count > 0,
        "images_sent": success_count,
        "total_images": len(image_urls)
    }


def send_products_to_whatsapp(phone_number: str, user_query: str, max_products: int = 5) -> bool:
    """
    Main function: Search products and send ALL images to WhatsApp.
    
    Args:
        phone_number: WhatsApp number with country code (e.g., "919876543210")
        user_query: Search query (e.g., "rolex watch", "michael bag")
        max_products: Maximum number of products to send (default: 5)
    
    Returns:
        True if successful, False otherwise
    """
    start_time = time.time()
    
    print("\n" + "="*70)
    print(f"📱 Sending to: {phone_number}")
    print(f"🔍 Query: {user_query}")
    print("="*70 + "\n")
    
    # Clean query (remove common words)
    import re
    query = user_query.lower()
    remove_words = ["chahiye", "dikhao", "show", "me", "muje", "mujhe", "ki", "ka", "ke", "de", "do"]
    
    # Use word boundaries (\b) to only match the exact whole word
    pattern = r'\b(?:' + '|'.join(remove_words) + r')\b'
    query = re.sub(pattern, '', query)
    
    # Clean up any extra spaces left behind
    query = ' '.join(query.split())
    
    print(f"🔍 Searching for: '{query}'")
    
    # Search products
    result = search_products(query, max_products)
    
    if result['status'] != 'success' or len(result['products']) == 0:
        print(f"❌ No products found for '{query}'\n")
        send_whatsapp_message(
            phone_number,
            f"😕 Sorry, no products found matching '{query}'.\n\nTry:\n• Brand names (Rolex, Louis Vuitton)\n• Product types (watch, bag)"
        )
        return False
    
    total_products = len(result['products'])
    total_images = result.get('total_images', 0)
    
    print(f"✅ Found {total_products} products with {total_images} total images\n")
    
    # Send initial message
    send_whatsapp_message(
        phone_number,
        f"✅ Found {total_products} products with {total_images} images matching '{query}'!\n\n⚡ Sending images..."
    )
    
    # Send all products sequentially (with rate limiting)
    total_images_sent = 0
    results = []
    
    for idx, product in enumerate(result['products'], 1):
        try:
            res = send_single_product_images(phone_number, product, idx, total_products)
            results.append(res)
            total_images_sent += res['images_sent']
        except Exception as e:
            print(f"❌ Error processing product: {e}")
    
    elapsed_time = time.time() - start_time
    
    # Send completion message
    send_whatsapp_message(
        phone_number,
        f"✅ Sent {total_images_sent} images from {len(results)} products in {elapsed_time:.1f} seconds!\n\nNeed more options? Just ask!"
    )
    
    print("="*70)
    print(f"✅ Complete! Sent {total_images_sent} images in {elapsed_time:.1f} seconds")
    print("="*70 + "\n")
    
    return total_images_sent > 0


# =====================================================
# USAGE EXAMPLES
# =====================================================

if __name__ == "__main__":
    import sys
    
    # Example 1: Command line usage
    if len(sys.argv) >= 3:
        phone = sys.argv[1]
        query = " ".join(sys.argv[2:])
        send_products_to_whatsapp(phone, query)
    
    # Example 2: Direct call
    else:
        print("\n" + "="*70)
        print("🤖 WhatsApp Product Sender")
        print("="*70)
        print("\nUsage:")
        print("  python whatsapp_sender.py <phone_number> <query>")
        print("\nExamples:")
        print("  python whatsapp_sender.py 919016220667 michael bag")
        print("  python whatsapp_sender.py 919016220667 rolex watch")
        print("  python whatsapp_sender.py 919016220667 louis vuitton")
        print("\nOr import and use:")
        print("  from whatsapp_sender import send_products_to_whatsapp")
        print("  send_products_to_whatsapp('919016220667', 'michael bag')")
        print("="*70 + "\n")
        
        # Test with default values
        print("Running test with default values...\n")
        send_products_to_whatsapp("919016220667", "michael")
