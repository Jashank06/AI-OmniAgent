# 📓 How to Train your Image Model on Google Colab

Use this guide to train your custom Image LoRA on Google Colab's GPU for FREE.

## 1. Setup Environment
Open [Google Colab](https://colab.research.google.com/) and create a new notebook. Ensure you are using a **T4 GPU** (Edit -> Notebook settings -> T4 GPU).

Run this in the first cell:
```python
!git clone https://github.com/huggingface/diffusers.git
!pip install -U ./diffusers
!pip install -r requirements_image.txt  # Copy the content of OmniAgent/train_image/requirements_image.txt here
!pip install accelerate transformers peft bitsandbytes
```

## 2. Prepare Dataset (Online or Local)

### Option A: Use an Online Dataset (Automated)
Run this to pull a dataset directly from Hugging Face Hub:
```python
!python OmniAgent/train_image/download_hf_dataset.py
# Default is 'poloclub/diffusiondb'. Aap script edit karke koi bi high-quality marketing dataset use kar sakte hain.
```

### Option B: Upload your own Dataset
Zipped folder `train_data.zip` ko Colab par upload karein aur extract karein:
```python
!unzip train_data.zip -d train_data
```

## 3. Start Training
Training command ko cell mein paste karein:
```python
!accelerate launch diffusers/examples/dreambooth/train_dreambooth_lora_sdxl.py \
  --pretrained_model_name_or_path="stabilityai/stable-diffusion-xl-base-1.0" \
  --pretrained_vae_model_name_or_path="madebyollin/sdxl-vae-fp16-fix" \
  --dataset_name="train_data" \
  --output_dir="sdxl-marketing-lora" \
  --caption_column="text" \
  --resolution=1024 \
  --train_batch_size=1 \
  --max_train_steps=1000 \
  --learning_rate=1e-4 \
  --lr_scheduler="constant" \
  --lr_warmup_steps=0 \
  --mixed_precision="fp16" \
  --push_to_hub \
  --hub_model_id="Jashank06/omniagent-image-lora" \
  --hub_token="YOUR_HF_TOKEN_HERE" \
  --checkpointing_steps=500 \
  --seed=42
```

## 4. Deploy to OmniAgent
Once training finishes, aapka model **Hugging Face Hub** par 'Jashank06/omniagent-image-lora' ke naam se live ho jayega. 

Iske baad hum `auto_marketing.py` ko is model se connect kar denge.
