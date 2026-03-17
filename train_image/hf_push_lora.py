import os
from huggingface_hub import HfApi, create_repo, upload_file
import logging

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

def push_lora_to_hub(
    local_path: str, 
    repo_id: str, 
    token: str,
    private: bool = True
):
    """
    Pushes the trained LoRA weights to Hugging Face Hub.
    """
    api = HfApi()
    
    try:
        log.info(f"🚀 Creating/Checking repository: {repo_id}")
        create_repo(repo_id=repo_id, token=token, private=private, exist_ok=True)
        
        # Determine the file to upload (usually pytorch_lora_weights.safetensors)
        if os.path.isdir(local_path):
            file_to_upload = os.path.join(local_path, "pytorch_lora_weights.safetensors")
        else:
            file_to_upload = local_path
            
        if not os.path.exists(file_to_upload):
            log.error(f"❌ Weight file not found at: {file_to_upload}")
            return False
            
        log.info(f"📤 Uploading {file_to_upload} to {repo_id}...")
        api.upload_file(
            path_or_fileobj=file_to_upload,
            path_in_repo="pytorch_lora_weights.safetensors",
            repo_id=repo_id,
            token=token
        )
        
        log.info(f"✨ Successfully pushed LoRA to: https://huggingface.co/{repo_id}")
        return True
        
    except Exception as e:
        log.error(f"❌ Failed to push to Hub: {e}")
        return False

if __name__ == "__main__":
    # Example usage for Colab
    import sys
    if len(sys.argv) < 3:
        print("Usage: python hf_push_lora.py <local_weight_path> <repo_id> <token>")
    else:
        push_lora_to_hub(sys.argv[1], sys.argv[2], sys.argv[3])
