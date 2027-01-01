import ollama

response = ollama.chat(
    model="qwen2.5:1.5b",
    messages=[
        {"role": "system", "content": "You are a friendly student support assistant. Keep answers short."},
        {"role": "user", "content": "What is the phone number of my university's counselling service?"},
    ],
)

print(response.message.content)