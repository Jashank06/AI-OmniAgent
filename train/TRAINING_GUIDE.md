# How to Train (Fine-Tune) Your Llama Model

Aapne `Modelfile` wala step kar liya hai, jo ki model ki "Personality" set karta hai. Agar aap chahte hain ki model aapke exact style aur data se **seekhe** (Deep Training), toh ye steps follow karein:

## Option 1: Using Google Colab (Recommended - Free & Fast)
Kyunki training ke liye heavy GPU chahiye hota hai, isliye Colab sabse best hai.

1. **Dataset Upload**: `OmniAgent/train/marketing_dataset.jsonl` file ko apne Google Drive ya Colab me upload karein.
2. **Use Unsloth**: Unsloth ek fast library hai Llama ko train karne ke liye.
3. **Draft Notebook**: Maine aapke liye ek notebook template banaya hai `train/fine_tune_llama.ipynb`. Aap ise Colab me open kar sakte hain.

## Option 2: Local Training (On Mac)
Agar aapke paas M1/M2/M3 Mac hai (8GB+ RAM), toh aap **MLX** use kar sakte hain.
1. `pip install mlx-lm`
2. Command:
   ```bash
   python -m mlx_lm.lora --model llama3.2-3b --data train/dataset/ --train --iters 100
   ```

## Workflow to Proceed
1. **Prepare Folder**: Hum dataset ko MLX/Unsloth ke compatible format me finalize karenge.
2. **Run Script**: Hum training script chalayenge.
3. **Convert to GGUF**: Training ke baad model ko `.gguf` me convert karke vapas Ollama me add karenge.

Aap btaiye, kya aap **Google Colab** use karna chahenge ya **Local Mac** par try karna hai? 
(Note: Local Mac slow ho sakta hai agar specs kam hain).
