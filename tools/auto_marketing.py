"""
tools/auto_marketing.py
───────────────────────
Composite tool that performs the full marketing workflow:
1. Generates ad copy via Fine-tuned Model.
2. Generates a matching marketing image via Pollinations.ai.
3. Posts to Facebook.
4. Posts to Instagram (using the Facebook hosted image URL).
"""

import logging
import httpx
import os
import urllib.parse
from datetime import datetime

from agent.tool_router import register
from llm.hf_client import hf_client
from core.config import settings

# Import siblings
from tools.facebook_tool import post_to_page as facebook_post
from tools.instagram_tool import post_image as instagram_post

log = logging.getLogger(__name__)

@register("marketing_run_daily_post")
async def run_daily_post(day_number: int, focus_area: str = "general awareness") -> str:
    """
    Automated job to generate and post marketing content.
    
    Parameters
    ----------
    day_number:
        The day index (1 to 7).
    focus_area:
        Campaign focus (e.g. 'Gmail limits', 'Analytics').
    """
    log.info("Starting automated marketing workflow for Day %d: %s", day_number, focus_area)
    
    # 1. Generate Ad Copy via Fine-tuned Model
    instruction = f"Write a catchy social media post for Day {day_number} of a marketing campaign."
    input_text = f"Focus area: {focus_area}. The app is 'Email Sender Pro', an AI-powered bulk email tool."
    
    try:
        copy = await hf_client.generate(instruction, input_text, max_new_tokens=250)
        log.info("Generated ad copy: %s", copy[:50])
    except Exception as e:
        log.error("Failed to generate copy: %s", e)
        return f"❌ Workflow failed at step 1 (Text): {e}"

    # 2. Generate Image (Using Custom LoRA if configured)
    image_prompt = (
        f"A professional, minimalist 3D isometric marketing graphic for a tech app 'Email Sender Pro', "
        f"focusing on {focus_area}, clean white background, vibrant gradients, high-quality render, 4k"
    )
    
    # Add trigger words if your LoRA was trained with any (adjust accordingly)
    image_prompt += ", omniagent style"
    
    image_path = f"/tmp/marketing_day_{day_number}_{datetime.now().strftime('%H%M%S')}.png"
    
    success_img = False
    
    # Try local LoRA inference first (requires torch/diffusers)
    try:
        if settings.hf_image_lora_model:
            log.info("Attempting local image generation with LoRA: %s", settings.hf_image_lora_model)
            import torch
            from diffusers import StableDiffusionXLPipeline
            
            device = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
            pipe = StableDiffusionXLPipeline.from_pretrained(
                "stabilityai/stable-diffusion-xl-base-1.0", 
                torch_dtype=torch.float16 if device != "cpu" else torch.float32,
                variant="fp16" if device != "cpu" else None
            )
            pipe.to(device)
            pipe.load_lora_weights(settings.hf_image_lora_model)
            
            image = pipe(image_prompt, num_inference_steps=30).images[0]
            image.save(image_path)
            log.info("LoRA-enhanced image generated successfully.")
            success_img = True
    except Exception as e:
        log.warning("Local LoRA inference failed or not available: %s. Falling back to API.", e)

    if not success_img:
        # Fallback to HF Inference API for image generation
        hf_img_model = "stabilityai/stable-diffusion-xl-base-1.0"
        hf_url = f"https://router.huggingface.co/hf-inference/models/{hf_img_model}"
        headers = {"Authorization": f"Bearer {settings.hf_api_token}"}
        
        try:
            log.info("Generating image via HuggingFace API: %s", hf_img_model)
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    hf_url,
                    json={"inputs": image_prompt},
                    headers=headers
                )
                if resp.status_code == 200:
                    with open(image_path, "wb") as f:
                        f.write(resp.content)
                    log.info("API image downloaded successfully (Size: %d bytes).", len(resp.content))
                    success_img = True
                else:
                    log.warning("HuggingFace Image API failed (%d): %s", resp.status_code, resp.text)
                    # Final emergency fallback to LoremFlickr for stability
                    fallback_url = "https://loremflickr.com/1024/1024/business,email,technology"
                    log.info("Using emergency fallback: %s", fallback_url)
                    resp = await client.get(fallback_url, follow_redirects=True)
                    if resp.status_code == 200:
                        with open(image_path, "wb") as f:
                            f.write(resp.content)
                        success_img = True
        except Exception as api_err:
            log.error("Image generation process failed: %s", api_err)

    if not success_img:
        return f"❌ Workflow failed at step 2 (Image Generation)."

    # 3. Post to Facebook
    try:
        fb_result = await facebook_post(message=copy, image_path=image_path)
        log.info("Facebook post success: %s", fb_result)
        # Expected format: "✅ Facebook post published (id=PHOTO_ID)(post_id=POST_ID)"
        # Post ID (the one on the timeline)
        post_id = fb_result.split("(post_id=")[-1].strip(")")
        # Photo ID (the specific media object)
        obj_id = fb_result.split("(id=")[-1].split(")")[0]
        log.info("Extracted IDs: photo_id=%s, post_id=%s", obj_id, post_id)
    except Exception as e:
        return f"❌ Workflow failed at step 3 (Facebook): {e}"

    # 4. Get Public URL from Facebook for Instagram
    try:
        # We need the direct Photo node for high-res images
        api_url = f"https://graph.facebook.com/v19.0/{obj_id}"
        async with httpx.AsyncClient() as client:
            resp = await client.get(api_url, params={
                "fields": "images,source",
                "access_token": settings.facebook_page_access_token
            })
            if resp.is_success:
                data = resp.json()
                # 'images' contains multiple sizes, the first one is usually the highest res
                public_url = data.get("images", [{}])[0].get("source") or data.get("source")
                if not public_url:
                    raise RuntimeError("No source URL found in photo object.")
                log.info("Got public URL for Instagram: %s", public_url[:60])
            else:
                raise RuntimeError(f"Failed to fetch photo details: {resp.text}")
    except Exception as e:
        log.warning("Could not get public URL for Instagram: %s. Skipping IG.", e)
        return fb_result + " ⚠️ Instagram skipped (No public URL)."

    # 5. Post to Instagram
    try:
        ig_result = await instagram_post(image_url=public_url, caption=copy)
        log.info("Instagram post success: %s", ig_result)
    except Exception as e:
        return fb_result + f" ❌ Instagram failed: {e}"

    # Cleanup image
    try:
        os.remove(image_path)
    except:
        pass

    return f"🚀 SUCCESS! Day {day_number} posted to Facebook & Instagram.\n\nFB: {fb_result}\nIG: {ig_result}"
