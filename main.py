import os
import sys
from scraper.config import IMAGE_STORE_DIR
from scraper.adapters.amazon_adapter import AmazonAdapter
from scraper.adapters.etsy_adapter import EtsyAdapter
from scraper.adapters.ebay_adapter import EbayAdapter
from scraper.filters.criteria_filter import CriteriaFilter
from scraper.vision.clip_prefilter.py import CLIPPrefilter  # Wait! Keep import clean: scraper.vision.clip_prefilter
from scraper.vision.gemini_analyzer import GeminiVisionAnalyzer
from scraper.trends.keyword_scope import get_keywords
from scraper.trends.cluster_trends import TrendClusterer
from scraper.storage.db import db_instance
from scraper.storage.image_store import ImageStore

# Let's fix the imports dynamically
from scraper.vision.clip_prefilter import CLIPPrefilter

def main():
    print("=========================================")
    print("Marketplace Scraper Discovery Pipeline")
    print("=========================================")

    # 1. Fetch search keywords
    keywords = get_keywords()
    print(f"[Pipeline] Targeting {len(keywords)} niche keywords:")
    for kw in keywords:
        print(f" - {kw}")

    # 2. Initialize Adapters
    print("\n[Pipeline] Initializing source adapters...")
    amazon = AmazonAdapter()
    etsy = EtsyAdapter()
    ebay = EbayAdapter()

    # 3. Discover candidates
    all_discovered = []
    print("\n[Pipeline] Phase 1: Marketplace Discovery...")
    try:
        amazon_listings = amazon.discover_listings(keywords)
        print(f" -> Found {len(amazon_listings)} Amazon listings")
        all_discovered.extend(amazon_listings)
    except Exception as e:
        print(f"[Pipeline] Amazon Discovery Failed: {e}")

    try:
        etsy_listings = etsy.discover_listings(keywords)
        print(f" -> Found {len(etsy_listings)} Etsy listings")
        all_discovered.extend(etsy_listings)
    except Exception as e:
        print(f"[Pipeline] Etsy Discovery Failed: {e}")

    try:
        ebay_listings = ebay.discover_listings(keywords)
        print(f" -> Found {len(ebay_listings)} eBay listings")
        all_discovered.extend(ebay_listings)
    except Exception as e:
        print(f"[Pipeline] eBay Discovery Failed: {e}")

    # Close selenium driver if any
    amazon.close()

    if not all_discovered:
        print("[Pipeline] No candidates discovered. Exiting.")
        return

    # 4. Filter by performance criteria
    print("\n[Pipeline] Phase 2: Performance/Traction Filtering...")
    criteria_filter = CriteriaFilter()
    filtered_listings = criteria_filter.filter_candidates(all_discovered)
    print(f" -> {len(filtered_listings)} / {len(all_discovered)} candidates passed initial traction filters")

    # 5. Visual Similarity Filtering (CLIP + Gemini)
    print("\n[Pipeline] Phase 3: Visual & Qualitative Matching...")
    clip_filter = CLIPPrefilter()
    gemini_analyzer = GeminiVisionAnalyzer()

    processed_candidates = []
    for item in filtered_listings:
        # Download image
        print(f"\nEvaluating: {item['title'][:50]}... ({item['source']})")
        local_path = ImageStore.download_image(item["image_url"], item["asin_or_id"])
        item["local_image_path"] = local_path

        if not local_path:
            print(" -> [Skip] Image download failed")
            continue

        # Stage A: Cosine Similarity
        similarity, best_ref = clip_filter.evaluate_image(local_path)
        item["similarity_score"] = similarity
        print(f" -> Local CLIP similarity: {similarity:.4f} (Best Match: {os.path.basename(best_ref)})")

        # Check visual similarity band
        passes, action = clip_filter.passes_filter(similarity)
        if action == "too_similar":
            item["status"] = "too_similar"
            print(" -> [Flag] Too similar to reference corpus (IP risk).")
            db_instance.save_candidate(item)
        elif action == "discard":
            item["status"] = "rejected"
            print(" -> [Reject] Too unrelated to target style.")
            db_instance.save_candidate(item)
        else:
            # Stage B: Gemini Vision
            print(" -> Passes Stage A. Requesting Stage B (Gemini Vision)...")
            analysis = gemini_analyzer.analyze_image(local_path, item["title"])
            
            # Enrich item
            item["is_handmade"] = analysis.get("is_handmade", True)
            item["style_attributes"] = analysis.get("style_attributes", {})
            item["novelty_score"] = analysis.get("novelty_score", 5)
            item["novelty_reasoning"] = analysis.get("novelty_reasoning", "")
            
            if item["is_handmade"]:
                item["status"] = "scraped"
                print(f" -> [Accept] Confirmed Handmade. Novelty Score: {item['novelty_score']}/10")
                processed_candidates.append(item)
            else:
                item["status"] = "rejected"
                print(" -> [Reject] Marked by Gemini as mass-manufactured / generic.")
            
            db_instance.save_candidate(item)

    # 6. Trend Clustering
    if processed_candidates:
        print("\n[Pipeline] Phase 4: Clustering Style Trends...")
        trend_clusterer = TrendClusterer()
        scored_clusters = trend_clusterer.cluster_and_score(processed_candidates)
        
        print("\n=== TOP DESIGN TRENDS SURFACED ===")
        for i, cluster in enumerate(scored_clusters[:3]):
            print(f"{i+1}. {cluster['cluster_name']} (Trend Score: {cluster['trend_score']})")
            print(f"   Count: {cluster['item_count']} items | Sellers: {cluster['distinct_shops']}")

    # 7. Cleanup & database persistent state check
    db_instance.close()
    print("\n[Pipeline] Discovery pipeline execution finished successfully.")

if __name__ == "__main__":
    main()
