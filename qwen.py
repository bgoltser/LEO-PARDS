import os
import sys
from dotenv import load_dotenv
from groq import Groq
#from dotenv import load_dotenv

load_dotenv()

if __name__ == '__main__':
    if not os.environ.get('GROQ_API_KEY'):
        print("ERROR: No API key found.")
        print("Please run: export GROQ_API_KEY='{your_api_key}'")
        sys.exit(1)

    client = Groq()
    completion = client.chat.completions.create(
    model="qwen/qwen3.8-27b",
    messages=[
      {
        "role": "user",
        "content": f"Analyze this link for vulnerabilities:  https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/telephony/java/android/telephony/satellite"
      }
    ],
    temperature=0.2,
    max_completion_tokens=2048,
    top_p=0.95,
    reasoning_effort="default",
    stream=True,
    stop=None
    )
    
    for chunk in completion:
        print(chunk.choices[0].delta.content or "", end="")
