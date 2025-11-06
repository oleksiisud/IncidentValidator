# Fire Incident JSON Validator - Hugging Face Edition 🤗

A free alternative using open-source AI models via Hugging Face Inference API

## Why Use the Hugging Face Version? 🎯

**Completely FREE** - No API costs, unlimited usage
**Open Source** - Uses community models like Mistral, Llama, Zephyr
**Privacy Friendly** - Can self-host models if needed
**No Vendor Lock-in** - Not tied to OpenAI
**Multiple Model Options** - Choose based on your needs

## Quick Comparison

| Feature | OpenAI Version | Hugging Face Version |
|---------|----------------|---------------------|
| **Cost** | ~$0.005-0.01 per validation | free |
| **Speed** | 2-5 seconds | 10-30 seconds |
| **Quality** | Excellent | Very Good |
| **Setup** | OpenAI API key | HF Token (free) |
| **Models** | GPT-4o-mini | Mistral, Llama, Zephyr, Mixtral |

## Installation

### 1. Set up the virtual environment
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# Mac
source .venv/bin/activate

cd openai
```

### 2. Install dependencies:
```bash
pip install -r requirements.txt
```

### 3. Get Free Hugging Face Token
1. Go to: https://huggingface.co/settings/tokens
2. Click "New token"
3. Name it (e.g., "incident-validator")
4. Role: **Read**
5. Click "Create"
6. Copy your token

### 4. Set Your Token
Enter in the .env file `HF_TOKEN=`

### 5. Run the App
```bash
streamlit run incident_validator_app_hf.py
```

## Usage

1. **Open the app** (runs in browser at http://localhost:8501)
2. **Enter HF token** in sidebar (if not set as environment variable)
3. **Choose model** - Zephyr 7B recommended for best balance
4. **Upload or paste** your incident JSON
5. **Click "🔍 Validate"**
6. **Review results** - may take 10-30 seconds

## Available Models

### Zephyr 7B Beta
- Excellent for chat/instructions
- Fast and efficient
- Good quality responses
- **Model ID:** `HuggingFaceH4/zephyr-7b-beta`

### Llama 2 7B Chat
- Meta's popular model
- Reliable and well-tested
- Moderate speed
- **Model ID:** `meta-llama/Llama-2-7b-chat-hf`

## How It Works

```
Your JSON → Hugging Face Inference API → Open-Source Model → Results
                    (100% FREE!)
```

The app:
1. Extracts narratives from your JSON
2. Sends prompt to Hugging Face API
3. Open-source model analyzes consistency
4. Returns scores, issues, and fixes
5. All completely free!

## First-Time Model Loading

⚠️ **Important:** The first time you use a model, it may take 10-20 seconds to load ("Model is loading..."). This is normal! Subsequent requests are much faster.

## Advantages of HF Version

### 1. Zero Cost 💰
- Unlimited validations
- No credit card required
- No usage limits on free tier

### 2. Privacy & Control 🔒
- Can self-host models if needed
- Open-source transparency
- No data sent to proprietary systems

### 3. Model Flexibility 🔄
- Switch between models easily
- Choose speed vs quality
- Try different approaches

### 4. Community Support 🤝
- Active open-source community
- Regular model improvements
- Many model options

## Limitations

**Slower:** 10-30 seconds vs 2-5 seconds for OpenAI
**Cold Start:** First request may take longer (model loading)
**JSON Parsing:** May occasionally need retry if model response isn't perfect JSON
**Internet Required:** Needs connection to Hugging Face API

## Tips for Best Results

### 1. Choose Right Model
- **Quick checks:** Mistral 7B or Zephyr 7B
- **Important validations:** Mixtral 8x7B
- **General use:** Mistral 7B (recommended)

### 2. Be Patient
- First request may take 20-30 seconds
- Don't refresh - wait for "Model is loading..." to clear
- Subsequent requests are faster

### 3. Retry if Needed
- If you get a parsing error, just click Validate again
- Model may need a second try to format JSON correctly
- Usually works on second attempt

## Troubleshooting

### "Please set HF_TOKEN"
**Solution:** Get free token at https://huggingface.co/settings/tokens and enter in sidebar

### "Model is loading..."
**Solution:** Wait 10-20 seconds. This is normal for first request. Be patient!

### "503 Service Unavailable"
**Solution:** Model is waking up. App will retry automatically. Wait ~20 seconds.

### "Could not parse model response"
**Solution:** Click "Validate" again. Sometimes needs a second try for perfect JSON.

### Slow Performance
**Solution:** 
- Use Mistral 7B instead of Mixtral for faster results
- First request is always slower (model loading)
- Consider OpenAI version if speed is critical

## Self-Hosting (Advanced)

Want even more control? You can:

1. **Use Hugging Face Spaces** - Deploy your own instance
2. **Local Inference** - Run models on your own hardware with `transformers`
3. **Private Endpoints** - Set up dedicated endpoints (paid)

See Hugging Face documentation for details.

## Comparison with OpenAI Version

### When to Use HF Version
- Cost is primary concern
- Don't mind waiting 10-30 seconds
- Prefer open-source solutions
- Want model flexibility
- Privacy is important

### When to Use OpenAI Version
- Need fast results (2-5 seconds)
- Want most consistent quality
- Already have OpenAI credits
- Validating many files quickly
- Production environment

### Why Not Both? 🎯
- Use **OpenAI** for quick daily checks
- Use **HF** for batch processing overnight
- Keep **HF** as free backup option

## Files

- **`incident_validator_app_hf.py`** - Hugging Face version
- **`incident_validator_app.py`** - OpenAI version (original)
- **`requirements.txt`** - Now includes both dependencies

## Running Both Versions

You can have both installed:

```bash
# OpenAI version
streamlit run incident_validator_app.py

# Hugging Face version
streamlit run incident_validator_app_hf.py
```

## Success Example

With `test_incident_with_issues.json`:

```
Model: Mistral 7B Instruct
Time: ~15 seconds (first run), ~10 seconds (subsequent)
Score: ~25-40/100 (correctly identifies issues)
Issues: 6-7 found (similar to OpenAI version)
Cost: $0.00 (FREE!)
```
