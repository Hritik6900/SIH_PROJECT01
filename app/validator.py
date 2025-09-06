import os
import json
from typing import Dict, Any
import google.generativeai as genai
from dotenv import load_dotenv

from app.utils import setup_logging

# Load environment variables
load_dotenv()

# Set up logger
logger = setup_logging("validator")

class LLMValidator:
    """LLM-based validator for timetable validation using Gemini AI only"""
    
    def __init__(self):
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if not gemini_api_key:
            logger.error("Gemini API key not found in environment variables")
            raise ValueError("Gemini API key not found. Please set GEMINI_API_KEY environment variable.")
        
        genai.configure(api_key=gemini_api_key)
        logger.info("Gemini client initialized")
    
    def validate_timetable(self, timetable: Dict[str, Any], constraints: Dict[str, Any]) -> Dict[str, Any]:
        """Validate a timetable using Gemini AI
        
        Args:
            timetable: The timetable to validate
            constraints: The constraints to validate against
            
        Returns:
            Dict containing validation results
        """
        prompt = self._prepare_validation_prompt(timetable, constraints)
        
        try:
            response = genai.chat.completions.create(
                model="models/chat-bison-001",
                messages=[{"author": "user", "content": prompt}]
            )
            
            result_text = response.choices[0].message.content.strip()
            
            json_start = result_text.find('{')
            json_end = result_text.rfind('}')
            if json_start >= 0 and json_end >= 0:
                json_str = result_text[json_start:json_end+1]
                result = json.loads(json_str)
            else:
                result = json.loads(result_text)
            
            logger.info("Gemini validation completed successfully")
            return result
        
        except Exception as e:
            logger.error(f"Failed to validate or parse Gemini response: {str(e)}")
            return {
                "valid": False,
                "error": str(e),
                "issues": ["Failed to validate timetable with Gemini AI"]
            }
    
    def _prepare_validation_prompt(self, timetable: Dict[str, Any], constraints: Dict[str, Any]) -> str:
        timetable_json = json.dumps(timetable, indent=2)
        constraints_json = json.dumps(constraints, indent=2)

        section_references = ""
        if "_metadata" in constraints and "sections" in constraints["_metadata"]:
            section_references = "\n\n# NEP Section References\n"
            for path, section in constraints["_metadata"]["sections"].items():
                section_references += f"- {path}: Section {section}\n"

        escaped_validation_json = """{{
          "valid": true/false,
          "issues": [
            {{
              "type": "issue_type",
              "description": "detailed description of the issue",
              "severity": "high/medium/low",
              "nep_section": "reference to relevant NEP section if available"
            }}
          ],
          "suggestions": [
            "suggestion 1",
            "suggestion 2"
          ],
          "nep_compliance_score": 0-100
        }}"""

        prompt = f"""
        You are an expert educational timetable validator specializing in NEP (National Education Policy) 2020 compliance. 
        Your task is to thoroughly validate a timetable against NEP constraints and provide detailed feedback.
        
        # Timetable
        ```
        {timetable_json}
        ```
        
        # NEP Constraints
        ```
        {constraints_json}
        ```
        {section_references}
        
        # Validation Instructions
        Please perform a comprehensive analysis of the timetable against the NEP constraints, focusing on:
        
        1. Faculty workload constraints:
           - Maximum courses per faculty: Ensure faculty are not assigned more than the maximum allowed courses
           - Minimum gap between classes: Verify faculty have adequate breaks between teaching sessions
           - Maximum teaching hours per day: Check that daily teaching hours don't exceed limits
        
        2. Student workload constraints:
           - Maximum courses per day: Ensure students don't have excessive daily course load
           - Maximum consecutive hours: Verify students have breaks between long sessions
           - Minimum break duration: Check that breaks between classes meet minimum requirements
           - Maximum lab hours per day: Ensure practical sessions don't exceed daily limits
        
        3. Room allocation constraints:
           - Required facilities: Verify courses are assigned to rooms with necessary equipment
           - Minimum capacity percentage: Ensure rooms can adequately accommodate enrolled students
        
        4. Credit distribution constraints:
           - Minimum/maximum credits per semester: Check semester credit loads are within acceptable ranges
           - Core vs. elective balance: Verify appropriate distribution between core and elective credits
        
        5. Time constraints:
           - Working hours: Ensure classes are scheduled within official working hours
           - Lunch breaks: Verify lunch periods are respected
           - Slot duration: Check that class durations follow policy guidelines
        
        6. NEP 2020 specific requirements:
           - Multidisciplinary approach: Assess if the timetable allows for cross-disciplinary learning
           - Flexibility: Evaluate if the schedule accommodates student choice and flexibility
           - Academic Bank of Credits compatibility: Check if the structure supports credit transfer
        
        Provide your analysis in the following JSON format:
        ```
        {escaped_validation_json}
        ```
        Only respond with the JSON output, no additional text.
        """
        return prompt

# Function to validate timetable using Gemini AI only
def validate_timetable(timetable: Dict[str, Any], constraints: Dict[str, Any]) -> Dict[str, Any]:
    validator = LLMValidator()
    return validator.validate_timetable(timetable, constraints)
