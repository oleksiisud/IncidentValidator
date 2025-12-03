import streamlit as st
import json
from openai import OpenAI
import os
from typing import Dict, List, Tuple, Any
import re
from dotenv import load_dotenv

# Load environment variables from .env file (for local development)
load_dotenv()

# Initialize OpenAI client
@st.cache_resource
def get_openai_client():
    """Get OpenAI API key from Streamlit secrets or environment variable"""
    try:
        # Try Streamlit secrets first (for deployed apps)
        api_key = st.secrets.get("OPENAI_API_KEY")
    except (AttributeError, KeyError, FileNotFoundError):
        # Fall back to environment variable (for local development)
        api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        st.error("""
        ⚠️ **OpenAI API Key not found!**
        
        For **local development**, you can either:
        
        1. Create a `.env` file in the project root with:
           ```
           OPENAI_API_KEY=sk-...
           ```
        
        2. Or set it as an environment variable:
           ```bash
           export OPENAI_API_KEY="sk-..."
           ```
        
        For **Streamlit Cloud deployment**, add it to your app's secrets:
        1. Go to your app settings → Secrets
        2. Add: `OPENAI_API_KEY = "sk-..."`
        
        Get your API key at: https://platform.openai.com/api-keys
        """)
        st.stop()
    
    return OpenAI(api_key=api_key)

def load_example_json() -> Dict:
    """Load the example JSON file to show correct structure"""
    # Try multiple possible paths
    possible_paths = [
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "example.json"),  # Parent dir
        os.path.join(os.path.dirname(__file__), "..", "example.json"),  # Relative path
        "example.json",  # Current directory
        os.path.join(os.getcwd(), "example.json"),  # Working directory
    ]
    
    for path in possible_paths:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            continue
    
    return {}

def load_data_dictionary() -> str:
    """Load the IncidentDataDictionary.txt file with field definitions"""
    # Try multiple possible paths
    possible_paths = [
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "IncidentDataDictionary.txt"),  # Parent dir
        os.path.join(os.path.dirname(__file__), "..", "IncidentDataDictionary.txt"),  # Relative path
        "IncidentDataDictionary.txt",  # Current directory
        os.path.join(os.getcwd(), "IncidentDataDictionary.txt"),  # Working directory
    ]
    
    for path in possible_paths:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read()
        except (FileNotFoundError, OSError):
            continue
    
    return ""

def extract_narratives(incident_data: Dict) -> Dict[str, Any]:
    """Extract narratives and comments from the incident data"""
    narratives = {
        "dispatch_comments": [],
        "impediment_narrative": "",
        "outcome_narrative": ""
    }
    
    # Extract dispatch comments
    if "dispatch" in incident_data and "comments" in incident_data["dispatch"]:
        narratives["dispatch_comments"] = [
            comment.get("comment", "") for comment in incident_data["dispatch"]["comments"]
        ]
    
    # Extract base narratives
    if "base" in incident_data:
        narratives["impediment_narrative"] = incident_data["base"].get("impediment_narrative", "")
        narratives["outcome_narrative"] = incident_data["base"].get("outcome_narrative", "")
    
    return narratives

def create_validation_prompt(incident_data: Dict, narratives: Dict) -> str:
    """Create a detailed prompt for GPT to validate the incident data"""
    
    # Load example JSON for reference
    example_json = load_example_json()
    example_section = ""
    if example_json:
        example_section = f"""
REFERENCE: CORRECT JSON STRUCTURE EXAMPLE
Below is an example of a correctly structured incident JSON payload. Use this as a reference for understanding the expected structure, field names, data types, and nesting:

{json.dumps(example_json, indent=2)}

"""
    
    # Load data dictionary for field definitions
    data_dictionary = load_data_dictionary()
    dictionary_section = ""
    if data_dictionary:
        dictionary_section = f"""
DATA DICTIONARY: FIELD DEFINITIONS AND VALID VALUES
Below is the complete data dictionary that defines all fields, their data types, and valid values. Use this to understand:
- Field names and their expected data types (text, boolean, numeric, integer, etc.)
- Valid enum values for fields that have specific allowed values
- Field descriptions and meanings

{data_dictionary}

"""
    
    prompt = f"""You are an expert validator for fire department incident reports. Your task is to check if the structured data in an incident JSON payload is consistent with the narrative descriptions provided.

CRITICAL: Respond ONLY with valid JSON. No explanations, no markdown, no text before or after the JSON.

VALIDATION RULES:
- Only flag issues if narratives MENTION something that is missing or wrong in the data
- DO NOT penalize if data has MORE than narratives mention (extra data is OK!)
- Focus on: missing data, wrong demographics, count mismatches, type conflicts
- Use the reference example below to understand the correct JSON structure and field formats
- Use the data dictionary below to verify field names, data types, and valid enum values

{dictionary_section}{example_section}NARRATIVES:

Dispatch Comments:
{chr(10).join(f"- {comment}" for comment in narratives['dispatch_comments']) if narratives['dispatch_comments'] else "None"}

Impediment Narrative:
{narratives['impediment_narrative'] or "None"}

Outcome Narrative:
{narratives['outcome_narrative'] or "None"}

STRUCTURED DATA SUMMARY:
IMPORTANT: The fields below marked with "_count" (like "casualty_rescues_count", "unit_responses_count") are COMPUTED HELPER FIELDS for validation purposes only. They DO NOT exist in the actual JSON structure. Arrays like "unit_responses" and "casualty_rescues" are just arrays - there are no separate count properties in the JSON.

{json.dumps({
    "incident_types": incident_data.get("incident_types", []),
    "casualty_rescues_count": len(incident_data.get("casualty_rescues", [])),
    "casualty_rescues": incident_data.get("casualty_rescues", []),
    "unit_responses_count": len(incident_data.get("unit_responses", [])),
    "unit_responses": [{"reported_unit_id": u.get("reported_unit_id"), "unit_neris_id": u.get("unit_neris_id")} for u in incident_data.get("unit_responses", [])],
    "dispatch": {
        "incident_number": incident_data.get("dispatch", {}).get("incident_number"),
        "incident_code": incident_data.get("dispatch", {}).get("incident_code"),
        "disposition": incident_data.get("dispatch", {}).get("disposition"),
        "unit_responses_count": len(incident_data.get("dispatch", {}).get("unit_responses", [])),
        "unit_responses": [{"reported_unit_id": u.get("reported_unit_id"), "unit_neris_id": u.get("unit_neris_id")} for u in incident_data.get("dispatch", {}).get("unit_responses", [])]
    },
    "base": {
        "incident_number": incident_data.get("base", {}).get("incident_number"),
        "department_neris_id": incident_data.get("base", {}).get("department_neris_id"),
        "displacement_count": incident_data.get("base", {}).get("displacement_count"),
        "displacement_causes": incident_data.get("base", {}).get("displacement_causes", []),
        "people_present": incident_data.get("base", {}).get("people_present"),
        "animals_rescued": incident_data.get("base", {}).get("animals_rescued")
    },
    "special_modifiers": incident_data.get("special_modifiers", []),
    "aids": incident_data.get("aids", []),
    "nonfd_aids": incident_data.get("nonfd_aids", []),
    "fire_detail": incident_data.get("fire_detail", {}),
    "hazsit_detail": incident_data.get("hazsit_detail", {}),
    "medical_details": incident_data.get("medical_details", []),
    "actions_tactics": incident_data.get("actions_tactics", {}),
    "exposures": incident_data.get("exposures", []),
}, indent=2)}

CRITICAL FIELD STRUCTURE RULES:
- Arrays like "unit_responses" and "casualty_rescues" are just arrays - they have NO separate count properties
- Only use field names that exist in the REFERENCE EXAMPLE JSON above
- DO NOT create new properties like "unit_responses_count" or "casualty_rescues_count" - these are validation helpers only
- When fixing fields, only include properties that exist in the actual JSON structure (see reference example)
- Arrays contain objects with their own properties - refer to the reference example for the correct structure

**Examples of what to flag:**
- Outcome narrative mentions "rescued a 70yo female and baby" but casualty_rescues array has 0 or 1 elements → ISSUE
- Outcome narrative mentions "rescued a 70yo female and baby" but casualty_rescues array shows two 30yo males → ISSUE
- Dispatch comments mention 4 different unit IDs but unit_responses array has fewer than 4 distinct unit responses → ISSUE
- Outcome narrative indicates structure fire but incident type is FIRE||OUTDOOR* → ISSUE
- Narrative mentions specific impediments (e.g., hoarding, access issues) but impediments field is missing or doesn't match → ISSUE

**Examples of what NOT to flag:**
- Outcome narrative mentions "rescued a 70yo female and baby" but casualty_rescues array has 4 elements → OK (more data is fine)
- No mention of rescues in narrative but casualty_rescues array has 4 elements → OK (narratives don't have to mention everything)
- Dispatch comments mention 4 units but unit_responses array has 6 unit responses → OK (more is fine)
- Incident type is specific (FIRE||STRUCTURE||ROOM_AND_CONTENTS_FIRE) but narrative doesn't specify the exact type → OK

**CRITICAL: Field Structure Rules:**
- Arrays like "unit_responses" and "casualty_rescues" are just arrays - they have NO separate count properties
- When creating "fixed_field", ONLY use properties that exist in the reference example JSON
- DO NOT create helper fields like "unit_responses_count" or "casualty_rescues_count" - these don't exist in the actual JSON
- If fixing an array element, include the entire object for that array element (e.g., the full unit_response object, not just a count)

OUTPUT FORMAT - Return ONLY this JSON structure (no other text):
{{
  "consistency_score": <number from 0-100, where 100 is perfect consistency>,
  "issues_found": [
    {{
      "severity": "<CRITICAL|MAJOR|MINOR>",
      "category": "<MISSING_DATA|INCONSISTENT_DATA|CONFLICTING_DATA>",
      "description": "<clear description of the issue>",
      "narrative_reference": "<exact quote from narrative that triggered this issue>",
      "data_field": "<field path in JSON that has the issue (e.g., 'base.displacement_count' or 'casualty_rescues[0].type')>",
      "expected": "<what was expected based on narrative>",
      "actual": "<what was actually found in data>",
      "proposed_fix": "<specific fix to apply>",
      "confidence_scores": {{
        "incorrectness_confidence": <number from 0-100, how confident we are this is incorrect>,
        "fix_confidence": <number from 0-100, how confident we are the proposed fix is correct>,
        "narrative_clarity": <number from 0-100, how clear/unambiguous the narrative reference is>
      }},
      "fixed_field": {{<give ONLY the fixed/changed property with all of its contents in JSON. Use ONLY field names that exist in the reference example. DO NOT create new properties like '*_count' fields - those are validation helpers only. For arrays, include the entire array element object that was changed.>}}
    }}
  ],
  "scoring_breakdown": {{
    "total_points_possible": 100,
    "points_deducted": <sum of all deductions>,
    "deduction_details": [
      {{
        "reason": "<reason for deduction>",
        "points": <points deducted>
      }}
    ]
  }},
  "_applied_fixes": {{
    "timestamp": "auto-generated",
    "changes_applied": [
      {{
        "field": "<field path in JSON that has the issue>",
        "comment": "<description of the change that was applied>",
        "confidence_scores": {{
            "incorrectness_confidence": <number from 0-100, how confident we are this issue is incorrect>,
            "fix_confidence": <number from 0-100, how confident we are the proposed fix is correct>,
            "narrative_clarity": <number from 0-100, how clear/unambiguous the narrative reference is>
        }},
        "fixed_field": {{<give ONLY the fixed/changed property with all of its contents in JSON. Use ONLY field names that exist in the reference example. DO NOT create new properties like '*_count' fields - those are validation helpers only. For arrays, include the entire array element object that was changed.>}},
      }}
    ],
  }},
}}

Your response must be ONLY the JSON object above. Start with {{ and end with }}. No explanations, no markdown, no additional text."""
    
    return prompt

def validate_with_gpt(client: OpenAI, incident_data: Dict, narratives: Dict) -> Dict:
    """Use GPT to validate the incident data against narratives"""
    
    prompt = create_validation_prompt(incident_data, narratives)
    
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Cheapest GPT-4 class model (~$0.005-0.01 per validation)
            messages=[
                {"role": "system", "content": "You are an expert fire incident data validator. Always respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,  # Low temperature for high consistency and deterministic results
            max_tokens=2048,  # Limit response length to control costs
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
    
    except Exception as e:
        st.error(f"Error calling OpenAI API: {str(e)}")
        return None

def safe_json_serialize(obj: Any) -> Any:
    """Safely serialize an object to JSON, handling circular references"""
    try:
        # First try normal JSON serialization
        json.dumps(obj)
        return obj
    except (ValueError, TypeError):
        # If that fails, try with a custom encoder that handles circular refs
        seen = set()
        def serialize(obj):
            obj_id = id(obj)
            if obj_id in seen:
                return "[Circular Reference]"
            seen.add(obj_id)
            
            if isinstance(obj, dict):
                return {k: serialize(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [serialize(item) for item in obj]
            elif isinstance(obj, (str, int, float, bool, type(None))):
                return obj
            else:
                return str(obj)
        
        try:
            return serialize(obj)
        except Exception:
            return {}

def apply_approved_fixes(incident_data: Dict, issues: List[Dict], approved_fixes: List[bool]) -> Dict:
    """Apply only the approved fixes to the incident data and return original JSON with fixes applied plus _applied_fixes section"""
    import copy
    
    # Start with a copy of the original JSON
    fixed_data = copy.deepcopy(incident_data)
    changes_applied = []
    
    def set_nested_value(data: Dict, path: str, value: Any) -> None:
        """Set a value in a nested dictionary using dot notation or array notation"""
        parts = path.split('.')
        current = data
        
        # Navigate to the parent of the target field
        for part in parts[:-1]:
            if '[' in part and ']' in part:
                # Handle array notation like "casualty_rescues[0]"
                key, index = part.split('[')
                index = int(index.rstrip(']'))
                if key not in current:
                    current[key] = []
                while len(current[key]) <= index:
                    current[key].append({})
                current = current[key][index]
            else:
                if part not in current:
                    current[part] = {}
                current = current[part]
        
        # Set the final value
        final_key = parts[-1]
        if '[' in final_key and ']' in final_key:
            key, index = final_key.split('[')
            index = int(index.rstrip(']'))
            if key not in current:
                current[key] = []
            while len(current[key]) <= index:
                current[key].append(None)
            current[key][index] = value
        else:
            current[final_key] = value
    
    def get_nested_value(data: Dict, path: str) -> Any:
        """Get a value from a nested dictionary using dot notation or array notation"""
        parts = path.split('.')
        current = data
        
        for part in parts:
            if '[' in part and ']' in part:
                key, index = part.split('[')
                index = int(index.rstrip(']'))
                if key not in current or not isinstance(current[key], list):
                    return None
                if index >= len(current[key]):
                    return None
                current = current[key][index]
            else:
                if part not in current:
                    return None
                current = current[part]
        
        return current
    
    def get_parent_field(data: Dict, path: str) -> Any:
        """Get the parent field containing the changed value, returning a clean copy"""
        parts = path.split('.')
        current = data
        
        # Navigate to the parent
        for part in parts[:-1]:
            if '[' in part and ']' in part:
                key, index = part.split('[')
                index = int(index.rstrip(']'))
                if key not in current or not isinstance(current[key], list):
                    return None
                if index >= len(current[key]):
                    return None
                current = current[key][index]
            else:
                if part not in current:
                    return None
                current = current[part]
        
        # Return a deep copy of the parent object to avoid circular references
        try:
            return copy.deepcopy(current)
        except Exception:
            # If deep copy fails, try to serialize/deserialize to break references
            try:
                return json.loads(json.dumps(current, default=str))
            except Exception:
                return current
    
    for idx, (issue, is_approved) in enumerate(zip(issues, approved_fixes)):
        if not is_approved:
            continue
        
        field_path = issue.get("data_field", "")
        expected_value = issue.get("expected", "")
        description = issue.get("description", "")
        confidence_scores = issue.get("confidence_scores", {})
        proposed_fix = issue.get("proposed_fix", "")
        
        # Try to parse expected_value as JSON if it's a string that looks like JSON
        try:
            if isinstance(expected_value, str) and (expected_value.strip().startswith('{') or expected_value.strip().startswith('[')):
                parsed_value = json.loads(expected_value)
            else:
                parsed_value = expected_value
        except (json.JSONDecodeError, AttributeError):
            parsed_value = expected_value
        
        # Apply the fix to the data structure
        try:
            set_nested_value(fixed_data, field_path, parsed_value)
        except Exception as e:
            # If we can't apply the fix, log it but continue
            st.warning(f"Could not apply fix to {field_path}: {str(e)}")
            continue
        
        # Get the fixed field from GPT response if available, otherwise extract from data
        fixed_field = issue.get("fixed_field")
        
        # If GPT didn't provide fixed_field, extract it from the data after applying the fix
        if fixed_field is None:
            fixed_field = get_parent_field(fixed_data, field_path)
        
        # Make a deep copy to avoid circular references when serializing to JSON
        if fixed_field is not None:
            try:
                fixed_field_copy = copy.deepcopy(fixed_field)
                # Verify it can be serialized, if not use safe serialization
                json.dumps(fixed_field_copy)
            except (ValueError, TypeError):
                # If deep copy has circular references, use safe serialization
                fixed_field_copy = safe_json_serialize(fixed_field)
        else:
            fixed_field_copy = {}
        
        # Track what was changed
        changes_applied.append({
            "field": field_path,
            "comment": description,
            "confidence_scores": {
                "incorrectness_confidence": confidence_scores.get("incorrectness_confidence", 0),
                "fix_confidence": confidence_scores.get("fix_confidence", 0),
                "narrative_clarity": confidence_scores.get("narrative_clarity", 0)
            },
            "fixed_field": fixed_field_copy
        })
    
    # Add _applied_fixes section to the fixed data (original JSON with fixes applied)
    if changes_applied:
        fixed_data["_applied_fixes"] = {
            "changes_applied": changes_applied
        }
    
    return fixed_data

def display_results(validation_result: Dict, incident_data: Dict):
    """Display validation results in Streamlit"""
    
    if not validation_result:
        return
    
    # Display Score
    st.header("Validation Results")
    
    score = validation_result.get("consistency_score", 0)
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Consistency Score", f"{score}/100")
    
    with col2:
        issues_count = len(validation_result.get("issues_found", []))
        st.metric("Issues Found", issues_count)
    
    with col3:
        points_deducted = validation_result.get("scoring_breakdown", {}).get("points_deducted", 0)
        st.metric("Points Deducted", points_deducted)
    
    # Score interpretation
    if score >= 90:
        st.success("✅ Excellent - Data is highly consistent with narratives")
    elif score >= 70:
        st.info("ℹ️ Good - Minor inconsistencies found")
    elif score >= 50:
        st.warning("⚠️ Fair - Several inconsistencies need attention")
    else:
        st.error("❌ Poor - Significant inconsistencies detected")
    
    # Scoring Breakdown
    if "scoring_breakdown" in validation_result:
        with st.expander("Score Breakdown"):
            breakdown = validation_result["scoring_breakdown"]
            
            for detail in breakdown.get("deduction_details", []):
                st.write(f"- **{detail['reason']}**: -{detail['points']} points")

def main():
    st.set_page_config(
        page_title="Incident JSON Validator",
        page_icon="🚒",
        layout="wide"
    )
    
    st.title("🚒 Fire Incident JSON Validator")
    st.markdown("###OpenAI GPT-4o-mini Edition")
    st.markdown("""
    Validate fire incident JSON payloads for internal consistency between narrative descriptions 
    and structured data using **GPT-4o-mini AI** (fast, accurate, ~$0.005-0.01 per validation).
    """)
    
    # Sidebar for information
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Check if API key is available
        try:
            api_key_available = bool(st.secrets.get("OPENAI_API_KEY"))
            key_source = "Streamlit Secrets"
        except (AttributeError, KeyError, FileNotFoundError):
            api_key_available = bool(os.getenv("OPENAI_API_KEY"))
            key_source = "Environment Variable"
        
        if api_key_available:
            st.success(f"✅ API Key configured ({key_source})")
        else:
            st.warning("⚠️ API Key not found")
            st.info("""
            **For local development:**
            
            1. Create a `.env` file in the project root:
               ```
               OPENAI_API_KEY=sk-...
               ```
            
            2. Or set environment variable:
               ```bash
               export OPENAI_API_KEY="sk-..."
               ```
            
            **For Streamlit Cloud:**
            Add to app secrets:
            `OPENAI_API_KEY = "sk-..."`
            """)
        
        st.markdown("---")
        st.markdown("### 📋 Workflow")
        st.markdown("""
        1. **Tab 1:** Upload JSON & Validate
        2. **Tab 2:** Review & Select Fixes
        3. **Tab 3:** Download Fixed JSON
        """)
        
        st.markdown("---")
        st.markdown("### ℹ️ About")
        st.markdown("""
        This validator checks if:
        - Narratives mention data that's missing
        - Narratives mention data that conflicts
        - Data quantities match narrative descriptions
        
        **Note:** Extra data not mentioned in narratives is OK!
        """)
    
    # Initialize session state
    if 'validation_complete' not in st.session_state:
        st.session_state.validation_complete = False
    if 'fixes_confirmed' not in st.session_state:
        st.session_state.fixes_confirmed = False
    
    # Create top-level tabs
    tab1, tab2, tab3 = st.tabs(["📤 Upload & Validate", "✅ Review & Select Fixes", "📥 Download Fixed JSON"])
    
    # ===== TAB 1: Upload & Validate =====
    with tab1:
        st.header("📁 Upload Incident JSON")
        uploaded_file = st.file_uploader("Choose a JSON file", type=['json'])
        
        # Or paste JSON
        st.markdown("**Or paste JSON directly:**")
        json_text = st.text_area("Paste JSON here", height=200)
        
        incident_data = None
        if uploaded_file:
            try:
                incident_data = json.load(uploaded_file)
                st.success("✅ JSON file loaded!")
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON file: {str(e)}")
        elif json_text:
            try:
                incident_data = json.loads(json_text)
                st.success("✅ JSON loaded!")
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {str(e)}")
        
        if incident_data and st.button("🔍 Validate Incident Data", type="primary", use_container_width=True):
            with st.spinner("Analyzing incident data with GPT-4o-mini..."):
                try:
                    # Extract narratives
                    narratives = extract_narratives(incident_data)
                    
                    # Validate with GPT (get_openai_client will handle API key check)
                    client = get_openai_client()
                    validation_result = validate_with_gpt(client, incident_data, narratives)
                    
                    # Store results in session state
                    st.session_state.incident_data = incident_data
                    st.session_state.narratives = narratives
                    st.session_state.validation_result = validation_result
                    st.session_state.validation_complete = True
                    st.session_state.fixes_confirmed = False
                    st.session_state.fix_selections = {}
                    
                    st.success("✅ Validation complete!")
                    st.info("👉 **Go to the 'Review & Select Fixes' tab to see the results and choose which fixes to apply.**")
                except Exception as e:
                    st.error(f"❌ Validation failed: {str(e)}")
        
        # Show extracted narratives if validation complete
        if st.session_state.validation_complete:
            st.markdown("---")
            with st.expander("📖 View Extracted Narratives"):
                narratives = st.session_state.narratives
                st.write("**Dispatch Comments:**")
                for comment in narratives["dispatch_comments"]:
                    st.write(f"- {comment}")
                
                st.write("**Impediment Narrative:**")
                st.write(narratives["impediment_narrative"] or "_None_")
                
                st.write("**Outcome Narrative:**")
                st.write(narratives["outcome_narrative"] or "_None_")
    
    # ===== TAB 2: Review & Select Fixes =====
    with tab2:
        if not st.session_state.validation_complete:
            st.warning("⚠️ Please upload and validate your JSON in **Tab 1** first.")
        else:
            validation_result = st.session_state.validation_result
            incident_data = st.session_state.incident_data
            issues = validation_result.get("issues_found", [])
            
            # Display validation results
            display_results(validation_result, incident_data)
            
            if issues:
                st.markdown("---")
                st.subheader("🔧 Select Fixes to Apply")
                st.markdown("For each issue below, choose whether to **Apply** or **Skip** the fix:")
                
                # Create selection for each issue
                for idx, issue in enumerate(issues):
                    severity = issue.get("severity", "UNKNOWN")
                    description = issue.get("description", "")
                    field = issue.get("data_field", "N/A")
                    fix = issue.get("proposed_fix", "")
                    expected = issue.get("expected", "")
                    actual = issue.get("actual", "")
                    confidence_scores = issue.get("confidence_scores", {})
                    incorrectness_conf = confidence_scores.get("incorrectness_confidence", 0)
                    fix_conf = confidence_scores.get("fix_confidence", 0)
                    narrative_clarity = confidence_scores.get("narrative_clarity", 0)
                    
                    # Color code by severity
                    if severity == "CRITICAL":
                        icon = "🔴"
                    elif severity == "MAJOR":
                        icon = "🟡"
                    else:
                        icon = "🔵"
                    
                    # Display issue in an expander
                    with st.expander(f"{icon} **Issue #{idx+1}**: {description}", expanded=(idx < 3)):
                        st.markdown(f"**Severity:** {severity} | **Field:** `{field}`")
                        st.markdown(f"**Proposed Fix:** {fix}")
                        
                        # Display confidence scores
                        st.markdown("**Confidence Scores:**")
                        conf_col1, conf_col2, conf_col3 = st.columns(3)
                        with conf_col1:
                            # Color code confidence levels
                            if incorrectness_conf >= 80:
                                conf_color = "🟢"
                            elif incorrectness_conf >= 60:
                                conf_color = "🟡"
                            else:
                                conf_color = "🔴"
                            st.metric(
                                f"{conf_color} Incorrectness Confidence",
                                f"{incorrectness_conf}%",
                                help="How confident we are this is actually incorrect"
                            )
                        with conf_col2:
                            if fix_conf >= 80:
                                conf_color = "🟢"
                            elif fix_conf >= 60:
                                conf_color = "🟡"
                            else:
                                conf_color = "🔴"
                            st.metric(
                                f"{conf_color} Fix Confidence",
                                f"{fix_conf}%",
                                help="How confident we are the proposed fix is correct"
                            )
                        with conf_col3:
                            if narrative_clarity >= 80:
                                conf_color = "🟢"
                            elif narrative_clarity >= 60:
                                conf_color = "🟡"
                            else:
                                conf_color = "🔴"
                            st.metric(
                                f"{conf_color} Narrative Clarity",
                                f"{narrative_clarity}%",
                                help="How clear and unambiguous the narrative reference is"
                            )
                        
                        col1, col2 = st.columns(2)
                        with col1:
                            st.markdown("**Expected:**")
                            st.code(expected, language="text")
                        with col2:
                            st.markdown("**Actual:**")
                            st.code(actual, language="text")
                        
                        st.markdown("---")
                        
                        # Radio button for decision
                        decision_key = f"fix_decision_{idx}"
                        default_value = st.session_state.fix_selections.get(decision_key, "Apply this fix")
                        
                        decision = st.radio(
                            f"Decision for Issue #{idx+1}:",
                            options=["Apply this fix", "Skip this fix"],
                            index=0 if default_value == "Apply this fix" else 1,
                            key=decision_key,
                            horizontal=True
                        )
                        
                        # Store in session state
                        st.session_state.fix_selections[decision_key] = decision
                
                # Confirm button
                st.markdown("---")
                if st.button("✅ Confirm Selections", type="primary", use_container_width=True):
                    st.session_state.fixes_confirmed = True
                    # Count approved fixes
                    approved = sum(1 for k, v in st.session_state.fix_selections.items() if v == "Apply this fix")
                    st.success(f"✅ Selections confirmed! {approved} fix(es) will be applied.")
                    st.info("👉 **Go to the 'Download Fixed JSON' tab to get your corrected file.**")
            else:
                st.success("🎉 No issues found - your JSON is already perfectly consistent!")
                st.info("👉 **Go to the 'Download Fixed JSON' tab to download your validated file.**")
    
    # ===== TAB 3: Download Fixed JSON =====
    with tab3:
        if not st.session_state.validation_complete:
            st.warning("⚠️ Please upload and validate your JSON in **Tab 1** first.")
        elif not st.session_state.fixes_confirmed and st.session_state.validation_result.get("issues_found", []):
            st.warning("⚠️ Please confirm your fix selections in **Tab 2** first.")
        else:
            st.header("📥 Download Fixed JSON")
            
            validation_result = st.session_state.validation_result
            incident_data = st.session_state.incident_data
            issues = validation_result.get("issues_found", [])
            
            if issues:
                # Count approved fixes
                fix_decisions = []
                for idx in range(len(issues)):
                    decision_key = f"fix_decision_{idx}"
                    decision = st.session_state.fix_selections.get(decision_key, "Apply this fix")
                    fix_decisions.append(decision == "Apply this fix")
                
                approved_count = sum(fix_decisions)
                
                st.info(f"📊 **{approved_count} of {len(issues)}** fixes will be applied to the downloaded JSON.")
                
                if approved_count > 0:
                    fixed_json = apply_approved_fixes(incident_data, issues, fix_decisions)
                    
                    # Display applied fixes with confidence scores
                    with st.expander("📊 View Applied Fixes with Confidence Scores", expanded=True):
                        applied_fixes = fixed_json.get("_applied_fixes", {}).get("changes_applied", [])
                        if applied_fixes:
                            for fix_idx, change in enumerate(applied_fixes):
                                st.markdown(f"### Fix #{fix_idx + 1}: {change.get('field', 'N/A')}")
                                st.markdown(f"**Comment:** {change.get('comment', 'N/A')}")
                                
                                # Display confidence scores for this fix
                                conf_scores = change.get("confidence_scores", {})
                                if conf_scores:
                                    conf_col1, conf_col2, conf_col3 = st.columns(3)
                                    with conf_col1:
                                        incorrectness_conf = conf_scores.get("incorrectness_confidence", 0)
                                        if incorrectness_conf >= 80:
                                            conf_color = "🟢"
                                        elif incorrectness_conf >= 60:
                                            conf_color = "🟡"
                                        else:
                                            conf_color = "🔴"
                                        st.metric(
                                            f"{conf_color} Incorrectness Confidence",
                                            f"{incorrectness_conf}%"
                                        )
                                    with conf_col2:
                                        fix_conf = conf_scores.get("fix_confidence", 0)
                                        if fix_conf >= 80:
                                            conf_color = "🟢"
                                        elif fix_conf >= 60:
                                            conf_color = "🟡"
                                        else:
                                            conf_color = "🔴"
                                        st.metric(
                                            f"{conf_color} Fix Confidence",
                                            f"{fix_conf}%"
                                        )
                                    with conf_col3:
                                        narrative_clarity = conf_scores.get("narrative_clarity", 0)
                                        if narrative_clarity >= 80:
                                            conf_color = "🟢"
                                        elif narrative_clarity >= 60:
                                            conf_color = "🟡"
                                        else:
                                            conf_color = "🔴"
                                        st.metric(
                                            f"{conf_color} Narrative Clarity",
                                            f"{narrative_clarity}%"
                                        )
                                
                                # Display fixed field
                                fixed_field = change.get('fixed_field', {})
                                st.markdown("**Fixed Field:**")
                                try:
                                    st.code(json.dumps(fixed_field, indent=2), language="json")
                                except (ValueError, TypeError):
                                    # Handle circular references gracefully
                                    safe_field = safe_json_serialize(fixed_field)
                                    st.code(json.dumps(safe_field, indent=2), language="json")
                                if fix_idx < len(applied_fixes) - 1:
                                    st.markdown("---")
                        else:
                            st.info("No fixes were applied.")
                    
                    # Display the fixed JSON in a code block for copying
                    st.subheader("📋 Fixed JSON Preview")
                    st.code(json.dumps(fixed_json, indent=2), language="json", line_numbers=False)
                    
                    st.download_button(
                        label=f"📥 Download JSON with {approved_count} Fix{'es' if approved_count != 1 else ''} Applied",
                        data=json.dumps(fixed_json, indent=2),
                        file_name=f"incident_fixed_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                        mime="application/json",
                        type="primary",
                        use_container_width=True,
                        help="Download your incident JSON with only the approved fixes applied"
                    )
                    
                    st.success("💡 The JSON includes an `_applied_fixes` section documenting all changes made.")
                else:
                    st.warning("⚠️ You have not selected any fixes to apply.")
                    
                    # Display original JSON
                    st.subheader("📋 Original JSON Preview")
                    st.code(json.dumps(incident_data, indent=2), language="json", line_numbers=False)
                    
                    st.download_button(
                        label="📥 Download Original JSON (No Changes)",
                        data=json.dumps(incident_data, indent=2),
                        file_name=f"incident_original_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                        mime="application/json",
                        use_container_width=True,
                        help="No fixes selected - download original JSON unchanged"
                    )
            else:
                # No issues - just show original
                st.success("✅ Your JSON is already consistent - no fixes needed!")
                
                st.subheader("📋 Validated JSON Preview")
                st.code(json.dumps(incident_data, indent=2), language="json", line_numbers=False)
                
                st.download_button(
                    label="📥 Download Validated JSON",
                    data=json.dumps(incident_data, indent=2),
                    file_name=f"incident_validated_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                    mime="application/json",
                    type="primary",
                    use_container_width=True
                )

if __name__ == "__main__":
    main()
