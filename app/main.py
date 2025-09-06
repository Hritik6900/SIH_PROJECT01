import os
import uvicorn
from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel
from typing import Dict, Any, Optional, List

from app.scheduler import generate_timetable
from app.validator import validate_timetable
from app.utils import load_nep_constraints, setup_logging, parse_nep_pdf, save_json_data

# Set up logger
logger = setup_logging("api")

# Create FastAPI app
app = FastAPI(
    title="Timetable Generation API",
    description="API for generating and validating timetables based on NEP constraints",
    version="1.0.0"
)

# Define request and response models
class ValidationRequest(BaseModel):
    timetable: Dict[str, Any]
    use_pdf_constraints: Optional[bool] = False  # Whether to use constraints from PDF
    # NOTE: 'provider' field removed to use Gemini AI only

class GenerateRequest(BaseModel):
    use_pdf_constraints: Optional[bool] = False  # Whether to use constraints from PDF

class GenerateResponse(BaseModel):
    timetable: Dict[str, Any]
    validation: Dict[str, Any]

class ValidationResponse(BaseModel):
    validation: Dict[str, Any]
    
class NEPPDFUploadResponse(BaseModel):
    success: bool
    message: str
    constraints: Optional[Dict[str, Any]] = None
    sections_found: Optional[List[str]] = None

@app.get("/")
async def root():
    """Root endpoint"""
    return {"message": "Timetable Generation API"}

@app.post("/generate", response_model=GenerateResponse)
async def generate_endpoint(request: GenerateRequest = Body(...)):
    try:
        logger.info("Received request to generate timetable")
        constraints = load_nep_constraints(use_pdf=request.use_pdf_constraints)
        result = generate_timetable(constraints=constraints)
        logger.info("Timetable generated successfully")
        return result
    except Exception as e:
        logger.error(f"Error generating timetable: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/validate", response_model=ValidationResponse)
async def validate_endpoint(request: ValidationRequest = Body(...)):
    try:
        logger.info(f"Received request to validate timetable using Gemini AI")  # Fixed log message
        constraints = load_nep_constraints(use_pdf=request.use_pdf_constraints)
        validation_result = validate_timetable(  # Calls Gemini AI validation only
            timetable=request.timetable,
            constraints=constraints,
        )
        logger.info("Timetable validation completed")
        return {"validation": validation_result}
    except Exception as e:
        logger.error(f"Error validating timetable: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/upload-nep-pdf", response_model=NEPPDFUploadResponse)
async def upload_nep_pdf_endpoint(file_path: str = Body(...)):
    try:
        logger.info(f"Received request to parse NEP PDF from {file_path}")
        if not os.path.exists(file_path):
            logger.error(f"File not found: {file_path}")
            return {
                "success": False,
                "message": f"File not found: {file_path}"
            }
        constraints = parse_nep_pdf(file_path)
        if not constraints:
            logger.error("Failed to parse NEP PDF")
            return {
                "success": False,
                "message": "Failed to parse NEP PDF"
            }
        sections_found = []
        if "_metadata" in constraints and "sections" in constraints["_metadata"]:
            sections_found = [f"{k}: Section {v}" for k, v in constraints["_metadata"]["sections"].items()]
        save_json_data(constraints, "nep_constraints_from_pdf.json")
        logger.info("NEP PDF parsed and saved successfully")
        return {
            "success": True,
            "message": "NEP PDF parsed and saved successfully",
            "constraints": constraints,
            "sections_found": sections_found
        }
    except Exception as e:
        logger.error(f"Error parsing NEP PDF: {str(e)}")
        return {
            "success": False,
            "message": f"Error parsing NEP PDF: {str(e)}"
        }

if __name__ == "__main__":
    logger.info("Starting Timetable Generation API")
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
