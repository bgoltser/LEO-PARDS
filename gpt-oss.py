import os
import sys
from dotenv import load_dotenv
from groq import Groq
from transformers import AutoTokenizer
import time

load_dotenv()

# Load the gpt-oss-120b tokenizer
tokenizer = AutoTokenizer.from_pretrained("openai/gpt-oss-120b")

# Maximum source-code tokens per chunk
CHUNK_SIZE = 4000

#######chunks = read_directory("satellite_codebase/satellite")

def chunk_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Convert source code into tokens
    tokens = tokenizer.encode(
        content,
        add_special_tokens=False
    )

    chunks = []

    # Divide tokens into manageable sections
    for i in range(0, len(tokens), CHUNK_SIZE):
        chunk_tokens = tokens[i:i + CHUNK_SIZE]

        chunk_text = tokenizer.decode(chunk_tokens)

        chunks.append({
            "filepath": filepath,
            "chunk_number": len(chunks) + 1,
            "total_tokens": len(chunk_tokens),
            "content": chunk_text
        })

    return chunks


###########################################################################

def read_directory(directory):
    all_chunks = []

    for root, dirs, files in os.walk(directory):

        dirs[:] = [
            d for d in dirs
            if d not in {
                ".git", "__pycache__", ".venv",
                "venv", "node_modules"
            }
        ]

        for filename in files:
            filepath = os.path.join(root, filename)

            if not filename.endswith((
                ".py", ".c", ".cpp", ".h", ".hpp",
                ".js", ".ts", ".java", ".go", ".rs"
            )):
                continue

            try:
                chunks = chunk_file(filepath)
                all_chunks.extend(chunks)

            except (UnicodeDecodeError, PermissionError):
                continue

    return all_chunks

###########################################################################

if __name__ == '__main__':
    if not os.environ.get('GROQ_API_KEY'):
        print("ERROR: No API key found.")
        print("Please run: export GROQ_API_KEY='{your_api_key}'")
        sys.exit(1)

    chunks = read_directory("satellite_codebase/satellite")

    output_dir = "results_gpt"
    os.makedirs(output_dir, exist_ok=True)

    if not chunks:
        print("[ERROR] No source files found.")
        sys.exit(1)

    print(f"[INFO] Total chunks: {len(chunks)}")

    client = Groq(
        timeout=300,
        max_retries=0
    )

    last_request_time = None

    # Analyze each chunk individually
    for chunk in chunks:

        # Wait between requests to respect rate limits
        if last_request_time is not None:
            elapsed = time.monotonic() - last_request_time
            wait = max(0, 60 - elapsed)

            if wait > 0:
                print(f"[INFO] Waiting {wait:.1f} seconds...")
                time.sleep(wait)

        print(
            f"\n[INFO] Analyzing {chunk['filepath']} "
            f"(Chunk {chunk['chunk_number']}, "
            f"{chunk['total_tokens']} tokens)"
        )

        last_request_time = time.monotonic()

        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an expert cybersecurity analyst. "
                        "Analyze source code for security vulnerabilities."
                    )
                },
                {
                    "role": "user",
                    "content": (
                        f"Analyze the following source code for vulnerabilities.\n"
                        f"File: {chunk['filepath']}\n"
                        f"Chunk: {chunk['chunk_number']}\n\n"
                        "Identify vulnerabilities, classify their severity, "
                        "explain their impact, and recommend fixes.\n\n"
                        + chunk["content"]
                    )
                }
            ],
            temperature=0.8,
            max_completion_tokens=900,
            top_p=0.95,
            reasoning_effort="medium",
            stream=True,
            stop=None
        )

        #############
        # Generate Markdown report filename
        filename = os.path.basename(chunk["filepath"])
        filename = f"{os.path.splitext(filename)[0]}_chunk_{chunk['chunk_number']}.md"
        
        report_path = os.path.join(output_dir, filename)
        
        print(f"\n[INFO] Saving analysis to {report_path}\n")
        
        try:
            with open(report_path, "w", encoding="utf-8") as report:
                
                report.write(f"# Security Analysis: {chunk['filepath']}\n\n")
                report.write(f"**Chunk:** {chunk['chunk_number']}\n\n")
                report.write("---\n\n")
                
                for response in completion:
                    content = response.choices[0].delta.content
                    
                    if content:
                        print(content, end="", flush=True)
                        report.write(content)
                        report.flush()
                        
        except Exception as e:
            with open(report_path, "a", encoding="utf-8") as report:
                report.write(
                    f"\n\n> **Analysis interrupted:** {type(e).__name__}: {e}\n"
                )

            print(f"\n[ERROR] Analysis interrupted: {e}")
            print(f"[INFO] Partial report saved: {report_path}")
            continue
            
        print(f"\n\n[INFO] Report saved: {report_path}")

        print("\n")

    print("\n========== ANALYSIS COMPLETE ==========")
