# Fire Incident JSON Validator 🚒

A Streamlit application that validates fire incident JSON payloads for internal consistency between narrative descriptions and structured data using AI-powered analysis (GPT).

## Features

- **Upload or Paste JSON**: Accept incident JSON files via upload or direct paste
- **AI-Powered Validation**: Uses GPT-4o-mini (cheapest GPT model) to analyze consistency
- **Smart Analysis**: Only flags issues where narratives mention something that's missing or conflicting
- **Detailed Reporting**: Provides:
  - Numeric consistency score (0-100)
  - List of issues with severity levels (Critical/Major/Minor)
  - Proposed fixes for each issue
  - Downloadable validation report

## Validation Rules

### What Gets Flagged (Loses Points):

- **Missing Data**: Narrative mentions something that's absent in structured data
  - Example: "rescued a 70yo female and baby" but `casualty_rescues` has 0 or 1 elements
  
- **Inconsistent Data**: Narrative mentions something that conflicts with structured data
  - Example: "rescued a 70yo female and baby" but `casualty_rescues` shows two 30yo males
  
- **Conflicting Types**: Narrative indicates one type but structured data shows another
  - Example: Outcome mentions "structure fire" but incident type is `FIRE||OUTDOOR*`

### What Does NOT Get Flagged (No Penalty):

- **Extra Data**: Structured data contains more than what's mentioned in narratives
  - Example: Narrative mentions 1 rescue but data has 4 rescues ✅ OK
  
- **Unmentioned Data**: Narratives don't mention something that exists in data
  - Example: No rescue mentioned but data has 4 rescues ✅ OK

## Installation

1. **Clone or download this repository**

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Set up OpenAI API key:**

   Option A: Environment variable
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```
   
   Option B: Enter in the app sidebar when running

## Usage

1. **Run the Streamlit app:**
```bash
streamlit run incident_validator_app.py
```

2. **The app will open in your browser** (usually at `http://localhost:8501`)

3. **Provide your OpenAI API key** in the sidebar (if not set as environment variable)

4. **Upload or paste your incident JSON**

5. **Click "🔍 Validate"** to analyze the data

6. **Review the results:**
   - Consistency score
   - Detailed list of issues
   - Proposed fixes
   - Download validation report

## Example

Using the provided `IncidentPayloadJsonExample.txt`, the validator will:

1. Extract narratives from:
   - `dispatch.comments`
   - `base.impediment_narrative`
   - `base.outcome_narrative`

2. Analyze consistency with structured data like:
   - `incident_types`
   - `casualty_rescues`
   - `unit_responses`
   - `displacement_count`
   - etc.

3. Provide a detailed report with scores and fixes

## Files Structure

```
.
├── incident_validator_app.py          # Main Streamlit application
├── requirements.txt                   # Python dependencies
├── README.md                          # This file
├── IncidentPayloadDefinitions.txt    # Data model definitions
└── IncidentPayloadJsonExample.txt    # Example incident JSON
```

## Key Components

### Narrative Extraction
The app extracts three key narrative fields:
- **Dispatch Comments**: Free-text comments from dispatch
- **Impediment Narrative**: Description of obstacles
- **Outcome Narrative**: Final incident disposition

### AI Analysis
Uses GPT-4o-mini with structured prompts to:
- Compare narratives against structured data
- Identify missing, inconsistent, or conflicting information
- Suggest specific fixes
- Calculate consistency score

### Results Display
- **Score Metrics**: Overall consistency score (0-100)
- **Issue Categorization**: By severity and type
- **Detailed Breakdown**: Points deducted for each issue
- **Fix Recommendations**: Specific actions to resolve issues
- **Downloadable Report**: JSON format for record-keeping

## API Costs

The app uses **GPT-4o-mini**, which is OpenAI's most cost-effective model:
- Very low cost per validation (typically < $0.01)
- Fast response times
- Sufficient accuracy for consistency checking

## Notes

- The validator focuses on **internal consistency** between free text and structured data
- The API itself enforces consistency within structured elements
- Manual review of proposed fixes is recommended before applying
- The app does not modify your original JSON files

## Troubleshooting

### "Please set OPENAI_API_KEY environment variable"
- Make sure you've entered your OpenAI API key in the sidebar or set it as an environment variable

### "Invalid JSON"
- Verify your JSON is properly formatted
- Use a JSON validator if needed

### API Errors
- Check your OpenAI API key is valid
- Ensure you have sufficient API credits
- Check your internet connection

## License

This tool is provided as-is for fire department incident data validation purposes.

