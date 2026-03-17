import json
import os

def prepare_dataset():
    input_file = "marketing_posts.json"
    output_file = "train/marketing_dataset.jsonl"
    
    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found.")
        return

    # Reading the raw JSON (Handling potentially malformed/duplicate keys if any)
    # The user's JSON had duplicate 'day' and 'time' keys in one object, 
    # which is unusual. We'll try to parse it safely.
    try:
        with open(input_file, 'r') as f:
            content = f.read()
            # If it's the duplicate key version, we might need a custom parser or 
            # just handle it as a list of dictionaries if possible.
            # For now, we'll assume a standard list of JSON objects for the dataset.
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                # Fallback: wrap in list if it's multiple objects not in a list
                data = json.loads(f"[{content.replace('}{', '},{')}]")

        if isinstance(data, dict):
            data = [data]

        with open(output_file, 'w') as f_out:
            for entry in data:
                # Format for fine-tuning (alpaca style or similar)
                instruction = "Generate a marketing post for Email Sender Pro."
                context = f"Day: {entry.get('day', 1)}, Time: {entry.get('time', '10:00')}"
                response = entry.get('text', "")
                
                jsonl_entry = {
                    "instruction": instruction,
                    "input": context,
                    "output": response
                }
                f_out.write(json.dumps(jsonl_entry) + "\n")
        
        print(f"Dataset prepared: {output_file}")
    except Exception as e:
        print(f"Error preparing dataset: {e}")

if __name__ == "__main__":
    prepare_dataset()
