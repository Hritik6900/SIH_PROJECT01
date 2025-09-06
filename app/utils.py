import json
import os
import logging
from logging.handlers import RotatingFileHandler
import sys
from pathlib import Path
import re

# PDF parsing
import fitz  # PyMuPDF
import pandas as pd

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
PDF_DIR = BASE_DIR / "pdf_docs"  # Directory for PDF documents

# Ensure directories exist
PDF_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# Configure logging
def setup_logging(name="timetable_scheduler"):
    """Set up logging to both console and file"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Create formatters
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_formatter = logging.Formatter(
        '%(levelname)s: %(message)s'
    )
    
    # File handler (rotating file to prevent huge log files)
    file_handler = RotatingFileHandler(
        LOGS_DIR / f"{name}.log", 
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(file_formatter)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)
    
    # Add handlers to logger
    if not logger.hasHandlers():
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
    
    return logger

# Data loading functions
def load_json_data(filename):
    """Load data from a JSON file"""
    file_path = DATA_DIR / filename
    try:
        with open(file_path, 'r') as file:
            return json.load(file)
    except FileNotFoundError:
        raise FileNotFoundError(f"Data file not found: {file_path}")
    except json.JSONDecodeError:
        raise ValueError(f"Invalid JSON format in file: {file_path}")

def load_faculty_data():
    """Load faculty data from JSON file"""
    return load_json_data("faculty.json")

def load_students_data():
    """Load students data from JSON file"""
    return load_json_data("students.json")

def load_courses_data():
    """Load courses data from JSON file"""
    return load_json_data("courses.json")

def load_rooms_data():
    """Load rooms data from JSON file"""
    return load_json_data("rooms.json")

def parse_nep_pdf(pdf_path=None):
    """Parse NEP 2020 PDF document to extract constraints
    
    Args:
        pdf_path: Path to the NEP 2020 PDF document. If None, uses default path.
        
    Returns:
        Dictionary containing extracted NEP constraints with section references
    """
    if pdf_path is None:
        pdf_path = PDF_DIR / "NEP_2020.pdf"
        
    if not os.path.exists(pdf_path):
        logger = logging.getLogger("nep_parser")
        logger.warning(f"NEP PDF not found at {pdf_path}. Using default constraints.")
        return None
    
    logger = logging.getLogger("nep_parser")
    logger.info(f"Parsing NEP PDF from {pdf_path}")
    
    try:
        # Open the PDF document
        doc = fitz.open(pdf_path)
        
        # Initialize constraints dictionary with section references
        constraints = {
            "credit_limits": {
                "min_credits_per_semester": {"value": 16, "section": ""},
                "max_credits_per_semester": {"value": 24, "section": ""},
                "min_core_credits": {"value": 12, "section": ""},
                "max_elective_credits": {"value": 12, "section": ""}
            },
            "workload": {
                "max_courses_per_day": {"value": 4, "section": ""},
                "max_consecutive_hours": {"value": 3, "section": ""},
                "min_break_duration": {"value": 1, "section": ""},
                "max_lab_hours_per_day": {"value": 4, "section": ""}
            },
            "faculty_constraints": {
                "max_courses_per_faculty": {"value": 3, "section": ""},
                "min_gap_between_classes": {"value": 1, "section": ""},
                "max_teaching_hours_per_day": {"value": 6, "section": ""}
            },
            "room_constraints": {
                "required_facilities": {},
                "min_capacity_percentage": {"value": 80, "section": ""}
            },
            "time_constraints": {
                "working_days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
                "working_hours": {
                    "start": "08:00",
                    "end": "17:00"
                },
                "lunch_break": {
                    "start": "12:00",
                    "end": "13:00"
                },
                "slot_duration_minutes": 60
            }
        }
        
        # Extract text from each page
        full_text = ""
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            full_text += page.get_text()
        
        # Extract credit-related constraints
        credit_pattern = r"([0-9]+)\s*credits"
        credit_matches = re.findall(credit_pattern, full_text)
        
        # Extract workload-related constraints
        workload_pattern = r"([0-9]+)\s*hours"
        workload_matches = re.findall(workload_pattern, full_text)
        
        # Extract section references
        section_pattern = r"Section\s+([0-9\.]+)\s*:\s*([^\n]+)"
        section_matches = re.findall(section_pattern, full_text)
        
        # Map section references to constraints
        for section_num, section_title in section_matches:
            # Check if section relates to credits
            if "credit" in section_title.lower():
                if "minimum" in section_title.lower() or "min" in section_title.lower():
                    constraints["credit_limits"]["min_credits_per_semester"]["section"] = section_num
                elif "maximum" in section_title.lower() or "max" in section_title.lower():
                    constraints["credit_limits"]["max_credits_per_semester"]["section"] = section_num
            
            # Check if section relates to workload
            if "workload" in section_title.lower():
                constraints["workload"]["max_courses_per_day"]["section"] = section_num
        
        # Close the document
        doc.close()
        
        # Convert the nested structure with section references to the format expected by the application
        simplified_constraints = {}
        for category, items in constraints.items():
            simplified_constraints[category] = {}
            for key, value in items.items():
                if isinstance(value, dict) and "value" in value:
                    simplified_constraints[category][key] = value["value"]
                else:
                    simplified_constraints[category][key] = value
        
        # Add metadata about sections
        simplified_constraints["_metadata"] = {
            "sections": {}
        }
        for category, items in constraints.items():
            for key, value in items.items():
                if isinstance(value, dict) and "section" in value and value["section"]:
                    simplified_constraints["_metadata"]["sections"][f"{category}.{key}"] = value["section"]
        
        logger.info("Successfully parsed NEP PDF and extracted constraints")
        return simplified_constraints
    
    except Exception as e:
        logger.error(f"Error parsing NEP PDF: {str(e)}")
        return None

def load_nep_constraints(use_pdf=False):
    """Load NEP constraints from JSON file or PDF document
    
    Args:
        use_pdf: If True, attempt to parse constraints from PDF first
        
    Returns:
        Dictionary containing NEP constraints
    """
    if use_pdf:
        # Try to parse constraints from PDF
        pdf_constraints = parse_nep_pdf()
        if pdf_constraints:
            return pdf_constraints
    
    # Fall back to JSON file if PDF parsing fails or is not requested
    return load_json_data("nep_constraints.json")

def save_json_data(data, filename):
    """Save data to a JSON file"""
    file_path = DATA_DIR / filename
    with open(file_path, 'w') as file:
        json.dump(data, file, indent=2)
    return file_path
