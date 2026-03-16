"""
WhatsApp Helper Module
Handles sending messages and media through Official WhatsApp Cloud API (Meta)
"""

import os
import requests
import logging
import time
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

# Official WhatsApp Cloud API Configuration
# These will be fetched dynamically from environment variables
def get_whatsapp_config():
    """Returns the current WhatsApp configuration from environment variables."""
    return {
        "access_token": os.getenv("WHATSAPP_ACCESS_TOKEN", ""),
        "phone_number_id": os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""),
        "api_version": os.getenv("WHATSAPP_API_VERSION", "v21.0")
    }

def get_auth_headers():
    """Generates fresh authorization headers for each request."""
    config = get_whatsapp_config()
    return {
        "Authorization": f"Bearer {config['access_token']}",
        "Content-Type": "application/json"
    }

def clean_phone_number(phone_number: str) -> str:
    """Clean and format phone number for WhatsApp Cloud API.
    
    WhatsApp Cloud API expects numbers WITHOUT the leading '+',
    e.g. '919876543210' not '+919876543210'.
    """
    phone = phone_number.replace("+", "").replace("-", "").replace(" ", "")
    if len(phone) == 10:
        phone = "91" + phone
    return phone

def send_whatsapp_message(phone_number: str, message: str, max_retries: int = 3) -> Optional[str]:
    """Send a text message via Official WhatsApp Cloud API with retry logic. Returns message ID or None."""
    phone = clean_phone_number(phone_number)
    
    config = get_whatsapp_config()
    api_url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_number_id']}/messages"
    headers = get_auth_headers()
    
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {
            "body": message
        }
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=15)
            if response.status_code in [200, 201]:
                data = response.json()
                logger.info(f"✅ Message sent to {phone_number} | API Response: {data}")
                messages = data.get("messages", [])
                if messages and len(messages) > 0:
                    return messages[0].get("id")
                return "sent"
            else:
                logger.warning(f"⚠️ Attempt {attempt + 1} failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.warning(f"⚠️ Attempt {attempt + 1} error: {e}")
        
        if attempt < max_retries - 1:
            time.sleep(1)
    
    logger.error(f"❌ Failed to send message after {max_retries} attempts")
    return None

def send_whatsapp_media(phone_number: str, media_url: str, caption: str = "", media_type: str = "image", max_retries: int = 3) -> Optional[str]:
    """Send media (image/video) via Official WhatsApp Cloud API using a public URL"""
    phone = clean_phone_number(phone_number)
    
    config = get_whatsapp_config()
    api_url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_number_id']}/messages"
    headers = get_auth_headers()
    
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": media_type,
        media_type: {
            "link": media_url,
        }
    }
    
    # Add caption if provided (supported for image, video, document)
    if caption:
        media_dict = payload[media_type]
        if isinstance(media_dict, dict):
            media_dict["caption"] = caption
    
    for attempt in range(max_retries):
        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=20)
            if response.status_code in [200, 201]:
                logger.info(f"✅ {media_type.capitalize()} sent to {phone_number}")
                data = response.json()
                messages = data.get("messages", [])
                if messages and len(messages) > 0:
                    return messages[0].get("id")
                return "sent"
            else:
                logger.warning(f"⚠️ Attempt {attempt + 1} failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.warning(f"⚠️ Attempt {attempt + 1} error: {e}")
        
        if attempt < max_retries - 1:
            time.sleep(1)
    
    logger.error(f"❌ Failed to send {media_type} after {max_retries} attempts")
    return None

def upload_whatsapp_media(file, content_type: str, max_retries: int = 3) -> Optional[str]:
    """Upload a media file to WhatsApp and return the media ID."""
    config = get_whatsapp_config()
    upload_url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_number_id']}/media"
    headers = {"Authorization": f"Bearer {config['access_token']}"}
    
    for attempt in range(max_retries):
        try:
            file.seek(0)
            files = {"file": (file.filename, file.stream, content_type)}
            data = {"messaging_product": "whatsapp", "type": content_type}
            response = requests.post(upload_url, headers=headers, files=files, data=data, timeout=30)
            
            if response.status_code in [200, 201]:
                result = response.json()
                media_id = result.get("id")
                logger.info(f"✅ Media uploaded to WhatsApp, ID: {media_id}")
                return media_id
            else:
                logger.warning(f"⚠️ Media upload attempt {attempt + 1} failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.warning(f"⚠️ Media upload attempt {attempt + 1} error: {e}")
        
        if attempt < max_retries - 1:
            time.sleep(1)
    
    logger.error("❌ Failed to upload media after all attempts")
    return None

def send_whatsapp_media_by_id(phone_number: str, media_id: str, caption: str = "", media_type: str = "image", max_retries: int = 3) -> Optional[str]:
    """Send media using a WhatsApp media ID (from upload)."""
    phone = clean_phone_number(phone_number)
    
    config = get_whatsapp_config()
    api_url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_number_id']}/messages"
    headers = get_auth_headers()
    
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": media_type,
        media_type: {
            "id": media_id,
        }
    }
    
    if caption and media_type in ["image", "video", "document"]:
        media_dict = payload[media_type]
        if isinstance(media_dict, dict):
            media_dict["caption"] = caption
    
    for attempt in range(max_retries):
        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=20)
            if response.status_code in [200, 201]:
                logger.info(f"✅ {media_type.capitalize()} sent by ID to {phone_number}")
                data = response.json()
                messages = data.get("messages", [])
                if messages and len(messages) > 0:
                    return messages[0].get("id")
                return "sent"
            else:
                logger.warning(f"⚠️ Attempt {attempt + 1} failed: {response.status_code} - {response.text}")
        except Exception as e:
            logger.warning(f"⚠️ Attempt {attempt + 1} error: {e}")
        
        if attempt < max_retries - 1:
            time.sleep(1)
    
    logger.error(f"❌ Failed to send {media_type} by ID after {max_retries} attempts")
    return None
