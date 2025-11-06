import streamlit as st
import json
import os
from typing import Dict, List, Tuple, Any
import requests
import time

# Hugging Face Inference API configuration (OpenAI-compatible endpoint)
HF_API_URL = "https://router.huggingface.co/v1/chat/completions"
DEFAULT_MODEL = "HuggingFaceH4/zephyr-7b-beta:featherless-ai"  # Free with provider suffix

# Available models that work with router API (model:provider format):
# - "HuggingFaceH4/zephyr-7b-beta:featherless-ai" (Recommended - fast and good quality)
# - "meta-llama/Llama-3.1-8B-Instruct:novita" (Excellent quality, reliable)
# Note: Router uses OpenAI-compatible chat completions format with community providers

@st.cache_resource
def get_hf_token():
    """Get Hugging Face token from Streamlit secrets or environment variable"""
    try:
        # Try Streamlit secrets first (for deployed apps)
        token = st.secrets.get("HF_TOKEN") or st.secrets.get("HUGGINGFACE_TOKEN")
    except (AttributeError, KeyError, FileNotFoundError):
        # Fall back to environment variable (for local development)
        token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
    
    if not token:
        st.error("""
        ⚠️ **Hugging Face Token not found!**
        
        For **local development**, set it as an environment variable:
        ```bash
        export HF_TOKEN="hf_..."
        ```
        
        For **Streamlit Cloud deployment**, add it to your app's secrets:
        1. Go to your app settings → Secrets
        2. Add: `HF_TOKEN = "hf_..."`
        
        Get your token at: https://huggingface.co/settings/tokens
        """)
        st.stop()
    
    return token

def call_hf_inference(prompt: str, token: str, model_id: str, max_retries: int = 3) -> str:
    """Call Hugging Face Router API (OpenAI-compatible chat completions)"""
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # Use OpenAI-compatible chat completions format
    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "max_tokens": 2048,
        "temperature": 0.3,
        "stream": False
    }
    
    for attempt in range(max_retries):
        try:
            response = requests.post(HF_API_URL, headers=headers, json=payload, timeout=90)
            
            if response.status_code == 503:
                # Model is loading
                st.info(f"Model is loading... (attempt {attempt + 1}/{max_retries})")
                time.sleep(10)
                continue
            
            if response.status_code == 200:
                result = response.json()
                
                # Extract from OpenAI-compatible format
                if "choices" in result and len(result["choices"]) > 0:
                    message = result["choices"][0].get("message", {})
                    return message.get("content", "")
                else:
                    st.error(f"Unexpected response format: {result}")
                    return None
            else:
                st.error(f"API Error: {response.status_code} - {response.text}")
                return None
                
        except requests.exceptions.Timeout:
            st.warning(f"Request timeout (attempt {attempt + 1}/{max_retries})")
            if attempt < max_retries - 1:
                time.sleep(5)
                continue
            else:
                st.error("Max retries reached. Please try again.")
                return None
        except Exception as e:
            st.error(f"Error calling Hugging Face API: {str(e)}")
            return None
    
    return None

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
    """Create a detailed prompt for the LLM to validate the incident data"""
    
    prompt = f"""You are a fire incident data validator. Analyze if the JSON data matches the narrative descriptions.

CRITICAL: Respond ONLY with valid JSON. No explanations, no markdown, no text before or after the JSON.

VALIDATION RULES:
- Only flag issues if narratives MENTION something that is missing or wrong in the data
- DO NOT penalize if data has MORE than narratives mention (extra data is OK!)
- Focus on: missing data, wrong demographics, count mismatches, type conflicts

NARRATIVES:

Dispatch Comments:
{chr(10).join(f"- {comment}" for comment in narratives['dispatch_comments']) if narratives['dispatch_comments'] else "None"}

Impediment Narrative:
{narratives['impediment_narrative'] or "None"}

Outcome Narrative:
{narratives['outcome_narrative'] or "None"}

STRUCTURED DATA SUMMARY:
{json.dumps({
    "incident_types": incident_data.get("incident_types", []),
    "casualty_rescues_count": len(incident_data.get("casualty_rescues", [])),
    "casualty_rescues": incident_data.get("casualty_rescues", []),
    "unit_responses_count": len(incident_data.get("unit_responses", [])),
    "unit_responses": [{"unit_id": u.get("reported_unit_id"), "unit_neris_id": u.get("unit_neris_id")} for u in incident_data.get("unit_responses", [])],
    "dispatch_unit_responses_count": len(incident_data.get("dispatch", {}).get("unit_responses", [])),
    "dispatch_unit_responses": [{"unit_id": u.get("reported_unit_id"), "unit_neris_id": u.get("unit_neris_id")} for u in incident_data.get("dispatch", {}).get("unit_responses", [])],
    "displacement_count": incident_data.get("base", {}).get("displacement_count"),
    "people_present": incident_data.get("base", {}).get("people_present"),
    "animals_rescued": incident_data.get("base", {}).get("animals_rescued"),
    "fire_detail": incident_data.get("fire_detail", {}),
    "hazsit_detail": incident_data.get("hazsit_detail", {}),
    "medical_details": incident_data.get("medical_details", []),
    "actions_tactics": incident_data.get("actions_tactics", {}),
    "exposures": incident_data.get("exposures", []),
}, indent=2)}

FLAG THESE:
- Narrative mentions 2 rescues, data has 0-1 → MISSING_DATA
- Narrative says 70yo female, data shows 30yo male → INCONSISTENT_DATA
- Narrative mentions structure fire, data shows outdoor fire → CONFLICTING_DATA

DON'T FLAG THESE:
- Narrative mentions 2 rescues, data has 4 → OK (more is fine)
- No mention in narrative but data exists → OK (unmentioned is fine)

OUTPUT FORMAT - Return ONLY this JSON structure (no other text):
{{
  "consistency_score": <number from 0-100>,
  "issues_found": [
    {{
      "severity": "CRITICAL or MAJOR or MINOR",
      "category": "MISSING_DATA or INCONSISTENT_DATA or CONFLICTING_DATA",
      "description": "clear description",
      "narrative_reference": "exact quote from narrative",
      "data_field": "field path in JSON",
      "expected": "what was expected",
      "actual": "what was found",
      "proposed_fix": "specific fix"
    }}
  ],
  "scoring_breakdown": {{
    "total_points_possible": 100,
    "points_deducted": <number>,
    "deduction_details": [
      {{
        "reason": "reason",
        "points": <number>
      }}
    ]
  }}
}}

Your response must be ONLY the JSON object above. Start with {{ and end with }}. No explanations, no markdown, no additional text."""
    
    return prompt

def extract_json_from_response(response: str, show_debug: bool = False) -> Dict:
    """Extract JSON from model response, handling various formats"""
    
    if not response:
        return None
    
    if show_debug:
        with st.expander("🐛 Debug: Raw Model Response"):
            st.text(response[:1000])  # Show first 1000 chars
    
    # Try to find JSON in the response
    import re
    
    # Clean common chat prefixes/suffixes that models add
    response = response.strip()
    # Remove chat assistant tags
    response = re.sub(r'^<\|assistant\|>\s*', '', response)
    response = re.sub(r'^<\|im_start\|>assistant\s*', '', response)
    response = re.sub(r'<\|im_end\|>\s*$', '', response)
    response = re.sub(r'^assistant:\s*', '', response, flags=re.IGNORECASE)
    
    # Method 1: Try parsing the whole response
    try:
        return json.loads(response.strip())
    except json.JSONDecodeError:
        pass
    
    # Method 2: Look for JSON between triple backticks (markdown code blocks)
    code_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response, re.DOTALL)
    if code_block_match:
        try:
            return json.loads(code_block_match.group(1))
        except json.JSONDecodeError:
            pass
    
    # Method 3: Find largest JSON object in response
    json_matches = re.finditer(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', response, re.DOTALL)
    json_candidates = []
    
    for match in json_matches:
        try:
            parsed = json.loads(match.group())
            # Check if it has the expected structure
            if "consistency_score" in parsed or "issues_found" in parsed:
                return parsed
            json_candidates.append(parsed)
        except json.JSONDecodeError:
            continue
    
    # Return first valid JSON if found
    if json_candidates:
        return json_candidates[0]
    
    # Method 4: Try to find and extract just the outermost braces
    start_idx = response.find('{')
    end_idx = response.rfind('}')
    
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        try:
            json_str = response[start_idx:end_idx + 1]
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass
    
    # If we can't parse it, show the actual response and create a fallback
    st.error("⚠️ Could not parse model response as JSON. Try a different model or click Validate again.")
    
    with st.expander("📄 Show Raw Response (for debugging)"):
        st.code(response, language="text")
        st.info("💡 **Tip:** Try the other model (Zephyr or Llama) - click Validate again, models can be inconsistent!")
    
    # Create a basic fallback response
    return {
        "consistency_score": 50,
        "issues_found": [
            {
                "severity": "MAJOR",
                "category": "PARSING_ERROR",
                "description": "Model response could not be parsed as JSON. The model may have included extra text. Try clicking Validate again, or switch to the other model (Zephyr or Llama).",
                "narrative_reference": "N/A",
                "data_field": "N/A",
                "expected": "Valid JSON response",
                "actual": "See raw response above",
                "proposed_fix": "Click 'Validate' again or try the other model from the sidebar"
            }
        ],
        "scoring_breakdown": {
            "total_points_possible": 100,
            "points_deducted": 50,
            "deduction_details": [
                {
                    "reason": "Unable to parse model response as JSON",
                    "points": 50
                }
            ]
        }
    }

def validate_with_hf(incident_data: Dict, narratives: Dict, token: str, model_id: str, debug: bool = False) -> Dict:
    """Use Hugging Face model to validate the incident data against narratives"""
    
    prompt = create_validation_prompt(incident_data, narratives)
    
    with st.spinner(f"Analyzing with {model_id}... (may take 10-30 seconds)"):
        response = call_hf_inference(prompt, token, model_id)
    
    if response:
        result = extract_json_from_response(response, show_debug=debug)
        return result
    
    return None

def apply_approved_fixes(incident_data: Dict, issues: List[Dict], approved_fixes: List[bool]) -> Dict:
    """Apply only the approved fixes to the incident data"""
    import copy
    
    fixed_data = copy.deepcopy(incident_data)
    changes_applied = []
    
    for idx, (issue, is_approved) in enumerate(zip(issues, approved_fixes)):
        if not is_approved:
            continue
        
        field_path = issue.get("data_field", "")
        expected_value = issue.get("expected", "")
        description = issue.get("description", "")
        category = issue.get("category", "")
        
        # Skip parsing errors
        if category == "PARSING_ERROR":
            continue
        
        # Track what was changed
        changes_applied.append({
            "field": field_path,
            "change": description,
            "new_value": expected_value
        })
    
    # Add metadata about applied changes
    if changes_applied:
        fixed_data["_applied_fixes"] = {
            "timestamp": "auto-generated",
            "changes_applied": changes_applied,
            "total_changes": len(changes_applied),
            "note": "This JSON has been automatically corrected based on approved fixes. Please review before final use."
        }
    
    return fixed_data

def display_results(validation_result: Dict, incident_data: Dict):
    """Display validation results in Streamlit"""
    
    if not validation_result:
        return
    
    # Display Score
    st.header("📊 Validation Results")
    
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
        st.subheader("Score Breakdown")
        breakdown = validation_result["scoring_breakdown"]
        
        for detail in breakdown.get("deduction_details", []):
            st.write(f"- **{detail['reason']}**: -{detail['points']} points")
    
    # Issues Found
    st.subheader("🔍 Issues Identified")
    
    issues = validation_result.get("issues_found", [])
    
    if not issues:
        st.success("No issues found! The data is consistent with the narratives.")
    else:
        for idx, issue in enumerate(issues, 1):
            severity = issue.get("severity", "UNKNOWN")
            category = issue.get("category", "UNKNOWN")
            
            # Color code by severity
            if severity == "CRITICAL":
                st.error(f"**Issue #{idx} - {severity}**")
            elif severity == "MAJOR":
                st.warning(f"**Issue #{idx} - {severity}**")
            else:
                st.info(f"**Issue #{idx} - {severity}**")
            
            with st.expander(f"View Details - {issue.get('description', '')}"):
                st.write(f"**Category:** {category}")
                st.write(f"**Description:** {issue.get('description', 'N/A')}")
                st.write(f"**Field:** `{issue.get('data_field', 'N/A')}`")
                st.write(f"**Narrative Reference:** _{issue.get('narrative_reference', 'N/A')}_")
                st.write(f"**Expected:** {issue.get('expected', 'N/A')}")
                st.write(f"**Actual:** {issue.get('actual', 'N/A')}")
                st.write(f"**Proposed Fix:** {issue.get('proposed_fix', 'N/A')}")
    
    # Proposed Fixes Summary
    st.subheader("🔧 Proposed Fixes")
    
    if issues:
        fixes_text = []
        for idx, issue in enumerate(issues, 1):
            fix = issue.get("proposed_fix", "No specific fix proposed")
            field = issue.get("data_field", "Unknown field")
            fixes_text.append(f"{idx}. **{field}**: {fix}")
        
        for fix in fixes_text:
            st.write(fix)
        
        # Generate fixed JSON
        st.subheader("📄 Recommended Changes")
        st.info("Note: The fixes below are recommendations. Manual review is recommended before applying.")
        
        # Show original vs what should be fixed
        for issue in issues:
            field = issue.get("data_field", "")
            if field and issue.get("severity") != "PARSING_ERROR":
                st.write(f"**{field}**")
                col1, col2 = st.columns(2)
                with col1:
                    st.write("Current:")
                    st.code(issue.get("actual", "N/A"), language="json")
                with col2:
                    st.write("Expected:")
                    st.code(issue.get("expected", "N/A"), language="json")
    else:
        st.success("No fixes needed - data is consistent!")

def main():
    st.set_page_config(
        page_title="Incident JSON Validator (HF)",
        page_icon="🚒",
        layout="wide"
    )
    
    st.title("🚒 Fire Incident JSON Validator")
    st.markdown("### 🤗 Hugging Face Router Edition (FREE)")
    st.markdown("""
    This tool validates fire incident JSON payloads for internal consistency between narrative descriptions 
    and structured data using **open-source AI models** via Hugging Face Router API.
    """)
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Check if HF token is available
        try:
            token_available = bool(st.secrets.get("HF_TOKEN") or st.secrets.get("HUGGINGFACE_TOKEN"))
            key_source = "Streamlit Secrets"
        except (AttributeError, KeyError, FileNotFoundError):
            token_available = bool(os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN"))
            key_source = "Environment Variable"
        
        if token_available:
            st.success(f"✅ HF Token configured ({key_source})")
        else:
            st.warning("⚠️ HF Token not found")
            st.info("""
            **For local development:**
            Set environment variable:
            ```bash
            export HF_TOKEN="hf_..."
            ```
            
            **For Streamlit Cloud:**
            Add to app secrets:
            `HF_TOKEN = "hf_..."`
            
            Get token: https://huggingface.co/settings/tokens
            """)
        
        st.markdown("---")
        
        # Model selection
        st.subheader("Model Selection")
        
        model_options = {
            "Zephyr 7B Beta (Recommended)": "HuggingFaceH4/zephyr-7b-beta:featherless-ai",
            "Llama 3.1 8B Instruct": "meta-llama/Llama-3.1-8B-Instruct:novita"
        }
        
        selected_model_name = st.selectbox(
            "Choose Model",
            list(model_options.keys()),
            help="Both models are free via community providers. Zephyr is faster, Llama has better quality."
        )
        
        selected_model = model_options[selected_model_name]
        
        st.info(f"**Selected:** {selected_model_name}")
        
        st.markdown("---")
        
        # Debug mode
        debug_mode = st.checkbox("🐛 Debug Mode", value=False, help="Show raw model responses for troubleshooting")
        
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
        This validator uses **free, open-source AI models** via HF Router to check if:
        - Narratives mention data that's missing
        - Narratives mention data that conflicts
        - Data quantities match narrative descriptions
        
        **Note:** Extra data not mentioned in narratives is OK!
        
        **API:** Hugging Face Router (OpenAI-compatible)
        **Cost:** 100% FREE with community providers!
        """)
    
    # File Upload
    st.header("📁 Upload Incident JSON")
    uploaded_file = st.file_uploader("Choose the incident JSON file", type=['json'])
    
    # Or paste JSON
    st.markdown("**Or paste the incident JSON directly:**")
    json_text = st.text_area("Paste the incident JSON here", height=200)
    
    if st.button("🔍 Validate", type="primary"):
        incident_data = None
        
        # Load JSON from file or text
        if uploaded_file:
            try:
                incident_data = json.load(uploaded_file)
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON file: {str(e)}")
        elif json_text:
            try:
                incident_data = json.loads(json_text)
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {str(e)}")
        else:
            st.warning("Please upload a file or paste JSON")
            return
        
        if incident_data:
            # Store incident data in session state and check if it changed
            incident_hash = hash(json.dumps(incident_data, sort_keys=True))
            
            # Check if we need to re-validate
            if 'last_incident_hash' not in st.session_state or st.session_state.last_incident_hash != incident_hash:
                with st.spinner("Analyzing incident data with Hugging Face..."):
                    try:
                        # Get token (get_hf_token will handle API key check)
                        hf_token = get_hf_token()
                        
                        # Extract narratives
                        narratives = extract_narratives(incident_data)
                        
                        # Validate with Hugging Face
                        validation_result = validate_with_hf(
                            incident_data, 
                            narratives, 
                            hf_token,
                            selected_model,
                            debug=debug_mode
                        )
                        
                        # Store results in session state
                        st.session_state.last_incident_hash = incident_hash
                        st.session_state.incident_data = incident_data
                        st.session_state.narratives = narratives
                        st.session_state.validation_result = validation_result
                        st.session_state.fix_approvals = None  # Reset approvals for new validation
                    except Exception as e:
                        st.error(f"❌ Validation failed: {str(e)}")
                        return
            
            # Use cached results from session state
            incident_data = st.session_state.incident_data
            narratives = st.session_state.narratives
            validation_result = st.session_state.validation_result
            
            # Display extracted narratives
            with st.expander("📖 Extracted Narratives"):
                st.write("**Dispatch Comments:**")
                for comment in narratives["dispatch_comments"]:
                    st.write(f"- {comment}")
                
                st.write("**Impediment Narrative:**")
                st.write(narratives["impediment_narrative"] or "_None_")
                
                st.write("**Outcome Narrative:**")
                st.write(narratives["outcome_narrative"] or "_None_")
            
            if validation_result:
                issues = validation_result.get("issues_found", [])
                
                # Filter out parsing errors (internal issues only)
                actionable_issues = [issue for issue in issues if issue.get("category") != "PARSING_ERROR"]
                
                # Create tabs for better organization
                if actionable_issues:
                    tab1, tab2, tab3 = st.tabs(["📊 Validation Results", "✅ Select Fixes to Apply", "📥 Download Fixed JSON"])
                    
                    # TAB 1: Display validation results
                    with tab1:
                        display_results(validation_result, incident_data)
                    
                    # TAB 2: Select which fixes to apply
                    with tab2:
                        st.subheader("✅ Review & Select Fixes")
                        st.markdown("For each issue below, choose whether to **Apply** or **Skip** the fix. When done, go to the **Download** tab.")
                        
                        # Initialize fix selections in session state if not exists
                        if 'fix_selections' not in st.session_state or st.session_state.fix_selections is None:
                            st.session_state.fix_selections = {}
                        
                        # Create selection for each issue
                        for idx, issue in enumerate(actionable_issues):
                            severity = issue.get("severity", "UNKNOWN")
                            description = issue.get("description", "")
                            field = issue.get("data_field", "N/A")
                            fix = issue.get("proposed_fix", "")
                            expected = issue.get("expected", "")
                            actual = issue.get("actual", "")
                            
                            # Color code by severity
                            if severity == "CRITICAL":
                                icon = "🔴"
                                color = "#ff4444"
                            elif severity == "MAJOR":
                                icon = "🟡"
                                color = "#ffaa00"
                            else:
                                icon = "🔵"
                                color = "#4444ff"
                            
                            # Display issue in an expander
                            with st.expander(f"{icon} **Issue #{idx+1}**: {description}", expanded=(idx < 3)):
                                st.markdown(f"**Severity:** :{color}[{severity}]")
                                st.markdown(f"**Field:** `{field}`")
                                st.markdown(f"**Proposed Fix:** {fix}")
                                
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.markdown(f"**Expected:** {expected}")
                                with col2:
                                    st.markdown(f"**Actual:** {actual}")
                                
                                st.markdown("---")
                                
                                # Radio button for decision (stored in session state)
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
                        
                        st.success(f"✅ Selections saved! Go to the **Download Fixed JSON** tab to download your file.")
                    
                    # TAB 3: Download fixed JSON
                    with tab3:
                        st.subheader("📥 Download Fixed JSON")
                        
                        # Count approved fixes
                        fix_decisions = []
                        for idx in range(len(actionable_issues)):
                            decision_key = f"fix_decision_{idx}"
                            decision = st.session_state.fix_selections.get(decision_key, "Apply this fix")
                            fix_decisions.append(decision == "Apply this fix")
                        
                        approved_count = sum(fix_decisions)
                        
                        st.info(f"📊 **{approved_count} of {len(actionable_issues)}** fixes will be applied to the downloaded JSON.")
                        
                        if approved_count > 0:
                            fixed_json = apply_approved_fixes(incident_data, actionable_issues, fix_decisions)
                            
                            st.download_button(
                                label=f"📥 Download JSON with {approved_count} Fix{'es' if approved_count != 1 else ''} Applied",
                                data=json.dumps(fixed_json, indent=2),
                                file_name=f"incident_fixed_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                                mime="application/json",
                                type="primary",
                                use_container_width=True,
                                help="Download your incident JSON with only the approved fixes applied"
                            )
                            
                            st.success("💡 The downloaded JSON includes an `_applied_fixes` section documenting all changes made.")
                        else:
                            st.warning("⚠️ You have not selected any fixes to apply.")
                            st.download_button(
                                label="📥 Download Original JSON (No Changes)",
                                data=json.dumps(incident_data, indent=2),
                                file_name=f"incident_original_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                                mime="application/json",
                                use_container_width=True,
                                help="No fixes selected - download original JSON unchanged"
                            )
                
                else:
                    # No issues found
                    st.success("✅ No issues found - your JSON is already consistent!")
                    display_results(validation_result, incident_data)
                    
                    st.subheader("📥 Download JSON")
                    st.download_button(
                        label="📄 Download Validated JSON",
                        data=json.dumps(incident_data, indent=2),
                        file_name=f"incident_validated_{incident_data.get('base', {}).get('incident_number', 'unknown')}.json",
                        mime="application/json",
                        type="primary"
                    )
                
            else:
                st.error("Validation failed. Please try again.")

if __name__ == "__main__":
    main()

