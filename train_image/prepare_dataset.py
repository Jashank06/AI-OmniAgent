import os
import json
from PIL import Image

def prepare_dataset(source_dir, output_dir):
    """
    Scans source_dir for images, resizes them (1024x1024), 
    and prepares a metadata.jsonl for training.
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    metadata = []
    
    valid_exts = (".png", ".jpg", ".jpeg", ".webp")
    
    print(f"📁 Processing images from {source_dir}...")
    
    for filename in os.listdir(source_dir):
        if filename.lower().endswith(valid_exts):
            try:
                img_path = os.path.join(source_dir, filename)
                img = Image.open(img_path).convert("RGB")
                
                # Resize to 1024x1024 (standard for SDXL)
                img = img.resize((1024, 1024), Image.LANCZOS)
                
                new_filename = f"processed_{filename}"
                save_path = os.path.join(output_dir, new_filename)
                img.save(save_path)
                
                # Prompt to associate with this image
                # In a real scenario, you'd want individual captions for each image
                caption = "A professional marketing graphic for Email Sender Pro app, futuristic tech style"
                
                metadata.append({
                    "file_name": new_filename,
                    "text": caption
                })
                print(f" ✅ Processed {filename}")
            except Exception as e:
                print(f" ❌ Failed {filename}: {e}")
                
    # Write metadata.jsonl
    with open(os.path.join(output_dir, "metadata.jsonl"), "w") as f:
        for entry in metadata:
            f.write(json.dumps(entry) + "\n")
            
    print(f"\n✨ Dataset ready in {output_dir}!")
    print(f"📊 Total images: {len(metadata)}")

if __name__ == "__main__":
    # Scaffolding for user to fill
    # Source: raw images folder
    # Output: training ready folder
    prepare_dataset("raw_images", "train_data")
