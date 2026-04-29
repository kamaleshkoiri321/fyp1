import os
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

load_dotenv()

huggingface_token = os.environ.get("HUGGINGFACE_API_TOKEN")
if not huggingface_token:
    raise RuntimeError(
        "Hugging Face token not found. Set HUGGINGFACE_API_TOKEN in your environment or in a .env file."
    )

client = InferenceClient(token=huggingface_token)

# Conversation history
messages = [{"role": "system", "content": "You are a helpful Q&A assistant. Answer briefly and accurately. Format: Answer: [direct response]"}]

print("Q&A with Qwen! Type 'quit' or 'exit' to stop.\n")

while True:
    question = input("Q: ").strip()
    if question.lower() in ['quit', 'exit', 'q']:
        print("Goodbye!")
        break
    
    messages.append({"role": "user", "content": question})
    
    completion = client.chat_completion(
        model="Qwen/Qwen2.5-7B-Instruct",
        messages=messages,
        max_tokens=150,
        temperature=0.3
    )
    
    answer = completion.choices[0].message.content
    print("A:", answer, "\n")
    
    messages.append({"role": "assistant", "content": answer})  # Keep history