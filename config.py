import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/scraper_db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
ETSY_API_KEY = os.getenv("ETSY_API_KEY", "")
EBAY_CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "")

# Visual Similarity Band Settings (Stage A CLIP)
MIN_SIMILARITY = float(os.getenv("MIN_SIMILARITY", "0.55"))
MAX_SIMILARITY = float(os.getenv("MAX_SIMILARITY", "0.92"))

# Traction Settings
VELOCITY_THRESHOLD = float(os.getenv("VELOCITY_THRESHOLD", "800.0"))
AMAZON_MIN_RATING = float(os.getenv("AMAZON_MIN_RATING", "3.5"))
AMAZON_MIN_REVIEWS = int(os.getenv("AMAZON_MIN_REVIEWS", "10"))

# Local store paths
IMAGE_STORE_DIR = os.getenv("IMAGE_STORE_DIR", os.path.join(os.path.dirname(__file__), "image_store_data"))
REFERENCE_DIR = os.getenv("REFERENCE_DIR", os.path.join(os.path.dirname(__file__), "reference_images"))

os.makedirs(IMAGE_STORE_DIR, exist_ok=True)
os.makedirs(REFERENCE_DIR, exist_ok=True)
