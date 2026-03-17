from datasets import load_dataset
import os
from PIL import Image

def download_and_prepare_hf_dataset(output_dir, limit_per_category=1000):
    """
    Downloads thousands of images from massive, stable Parquet datasets.
    Categories: Professional Posters/Visuals, People, Characters.
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # Massive Parquet datasets (verified stable)
    datasets_to_load = [
        {"path": "PosterCraft/Poster100K", "name": None, "category": "professional"},
        {"path": "lambdalabs/naruto-blip-captions", "name": None, "category": "characters"},
        {"path": "Bingsu/Human_Action_Recognition", "name": None, "category": "people"}
    ]

    metadata = []
    total_count = 0
    
    def process_one(path, name, category):
        nonlocal total_count
        print(f"🚀 Loading category '{category}' from '{path}' (Limit: {limit_per_category})...")
        try:
            # Streaming handles large datasets without disk pressure
            ds = load_dataset(path, name=name, split="train", streaming=True)
            cat_count = 0
            for item in ds:
                if cat_count >= limit_per_category:
                    break
                
                # Column mapping for Posters (uses 'image' and 'caption')
                # Others use 'image'/'text'
                img = item.get("image") or item.get("jpg") or item.get("png")
                caption = item.get("caption") or item.get("text") or item.get("prompt")
                
                if not isinstance(img, Image.Image):
                    continue

                # Scale to SDXL standard
                img = img.convert("RGB").resize((1024, 1024), Image.LANCZOS)
                filename = f"{category}_{cat_count}.png"
                img.save(os.path.join(output_dir, filename))
                
                metadata.append({
                    "file_name": filename,
                    "text": caption if caption else f"A professional {category} graphic"
                })
                cat_count += 1
                total_count += 1
                if total_count % 50 == 0:
                    print(f" ✅ Processed {total_count} total images...")
        except Exception as e:
            print(f" ⚠️ Failed to load {path}: {e}")

    # Process all categories
    for d in datasets_to_load:
        process_one(d["path"], d["name"], d["category"])

    # Final metadata save
    import json
    with open(os.path.join(output_dir, "metadata.jsonl"), "w") as f:
        for entry in metadata:
            f.write(json.dumps(entry) + "\n")

    print(f"\n✨ Large-scale dataset ready in {output_dir}!")
    print(f"📊 Total professional images saved: {total_count}")

if __name__ == "__main__":
    download_and_prepare_hf_dataset("train_data", limit_per_category=1000)
