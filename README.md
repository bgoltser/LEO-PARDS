# LEO-PARDS

## Intro

## Satellite Coverage Demo

Run the offline replay from the repo root after installing the Python dependencies

```bash
python -m sim.gap_demo
```

See the [simulation guide](sim/simulation.md) for setup, the 20-second gap experiment, and how to read the results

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
python3 -m venv qwen-env
```
  
Run the virtual environment.
```
source qwen-env/bin/activate
```

Install Dependencies.
```
pip install -r requirements.txt
```

## Run the Android code analysis

With the virtual environment active and the Groq API key set, run either model from the repository root

| Model | Command | Saved analysis |
| --- | --- | --- |
| Qwen 3.8-27B | `python qwen.py` | [Qwen results](results_qwen/) |
| GPT-OSS-120B | `python gpt-oss.py` | [GPT-OSS results](results_gpt/) |

The saved outputs contain preliminary observations to check against the Android source

## Problems
Occasionally GPT-OSS would give no response for certain chunks.

## AI/LLM Usage
### Google AI
Used solely to help setup Qwen 3.8-27B and Groq.
### ChatGPT
Used to download the Android satellite codebase, help Qwen access its files, and assist with writing, testing, and documenting the demo.
### Qwen 3.8-27B and GPT-OSS-120B
Used to analyze the Android satellite codebase
