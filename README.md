# LEO-PARDS

## Intro

## Setup

### Qwen 3.8-27B
Add the API Key.  
Copy the .env.example file into .env  
```
cp .env.example .env
```

Add your Groq API Key into .env.
  

Create a virtual environment.  
```
python3 -m venv env
```
  
Run the virtual environment.
```
source env/bin/activate
```

Install Dependencies.
```
pip install -r requirements.txt
```

## Run
### Qwen 3.8-27B
```
python3 qwen.py
```

### GPT-OSS-120B
```
python3 gpt-oss.py
```

## Results

All results are found in results_\{model_name}

## Problems
Occasionally GPT-OSS would give no response for certain chunks.

## AI/LLM Usage
### Google AI
Used solely to help setup Qwen 3.8-27B and Groq.
### ChatGPT
Used to download codebase and help Qwen access the codebase files.
### Qwen 3.8-27B & GPT-OSS-120B
Used to analyze the codebase.