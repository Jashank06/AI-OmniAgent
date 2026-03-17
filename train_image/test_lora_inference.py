import torch
from diffusers import StableDiffusionXLPipeline, AutoencoderKL
from huggingface_hub import login
import os

def test_inference(
    base_model="stabilityai/stable-diffusion-xl-base-1.0",
    lora_repo="Jashank06/omniagent-image-lora",
    prompt="A professional marketing graphic for an AI email tool, clean 3D isometric style, vibrant blue and purple gradients, high resolution",
    output_path="test_lora_output.png"
):
    # Fix for MPS Out Of Memory on Mac
    os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.0"

    # Determine device first
    device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    
    # SDXL fundamentally produces NaNs (black images) in float16 on Mac MPS. 
    # It must be run in float32 on Macs.
    dtype = torch.float32 if device == "mps" else torch.float16
    
    # We load the normal precision base model on Mac, and fp16 on CUDA
    variant = None if device == "mps" else "fp16"

    print("🚀 Loading VAE...")
    vae = AutoencoderKL.from_pretrained(
        "madebyollin/sdxl-vae-fp16-fix", 
        torch_dtype=dtype,
        use_safetensors=True
    )

    print(f"🚀 Loading base model: {base_model} in {dtype}")
    pipe = StableDiffusionXLPipeline.from_pretrained(
        base_model, 
        vae=vae,
        torch_dtype=dtype, 
        variant=variant,
        use_safetensors=True
    )
    
    pipe.to(device)
    
    # Memory optimization for Mac to prevent crash (especially needed for float32)
    if device == "mps":
        pipe.enable_attention_slicing()
        # pipe.enable_model_cpu_offload() # Uncomment if you still get Out Of Memory errors
        
    print(f"✅ Model loaded on {device}")

    print(f"📦 Loading LoRA weights from: {lora_repo}")
    pipe.load_lora_weights(lora_repo)
    print("✅ LoRA weights merged.")

    print(f"🎨 Generating image for prompt: '{prompt}'")
    # Using 10 steps and smaller resolution for testing the black image fix
    # SDXL is meant for 1024x1024, but 512x512 requires less VAE memory on Mac
    generator = torch.Generator(device=device).manual_seed(42)
    
    # We need to run the actual generation in autocast if VAE is fp32
    image = pipe(
        prompt, 
        num_inference_steps=10, 
        guidance_scale=7.5, 
        generator=generator,
        height=512,
        width=512
    ).images[0]
    
    image.save(output_path)
    print(f"✨ Image saved to: {output_path}")

if __name__ == "__main__":
    # Note: Requires HF_TOKEN env var if repo is private
    test_inference()
