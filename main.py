from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import json
import os
import uuid
from datetime import datetime
import google.generativeai as genai
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = FastAPI()

# CORS middleware
# Get allowed origins from environment variable or use defaults
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for serving uploaded images
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Database file
DB_FILE = "database.json"

# Initialize database if it doesn't exist
if not os.path.exists(DB_FILE):
    with open(DB_FILE, "w") as f:
        json.dump({"complaints": []}, f)

# Load database
def load_db():
    with open(DB_FILE, "r") as f:
        return json.load(f)

# Save database
def save_db(data):
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=2)

# Initialize Gemini API
# You'll need to set GEMINI_API_KEY environment variable or replace with your key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    print(f"✅ Gemini API key loaded (length: {len(GEMINI_API_KEY)})")
else:
    print("⚠️  WARNING: GEMINI_API_KEY not found. Complaint generation will not work.")
    print("   Set it in .env file or as environment variable.")

# Request models
class GenerateComplaintRequest(BaseModel):
    issue_description: str
    location: str

class StatusUpdateRequest(BaseModel):
    status: str

@app.post("/generate-complaint")
async def generate_complaint(request: GenerateComplaintRequest):
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="Gemini API key not configured. Please set GEMINI_API_KEY environment variable or add it to .env file")
    
    try:
        # Use gemini-2.5-flash (latest flash model) or gemini-flash-latest
        # gemini-1.5-flash is not available with this API key
        model = None
        model_names = ['gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-flash-latest', 'gemini-pro']
        
        for model_name in model_names:
            try:
                model = genai.GenerativeModel(model_name)
                print(f"✅ Using model: {model_name}")
                break
            except Exception as e:
                print(f"⚠️  Failed to load {model_name}: {e}")
                if model_name == model_names[-1]:  # Last model failed
                    raise Exception(f"Could not load any model. Tried: {model_names}. Last error: {e}")
                continue
        
        if model is None:
            raise Exception("Could not initialize any Gemini model")
        
        prompt = f"""You are an assistant that converts campus issue descriptions into formal complaint letters.

Write a professional and polite complaint letter addressed to the college administration.

Rules:

Use a formal tone

Include a clear subject line

Describe the issue clearly

Mention the provided location

Request prompt action

Do not add extra assumptions

Keep it concise and professional

Issue Description:
"{request.issue_description}"

Location:
"{request.location}"
"""
        
        response = model.generate_content(prompt)
        generated_complaint = response.text
        
        return {"generated_complaint": generated_complaint}
    except Exception as e:
        error_msg = str(e)
        print(f"Error generating complaint: {error_msg}")  # Log to console
        raise HTTPException(
            status_code=500, 
            detail=f"Error generating complaint: {error_msg}. Please check your Gemini API key and ensure it's valid."
        )

@app.post("/submit-complaint")
async def submit_complaint(
    image: UploadFile = File(...),
    issue_description: str = Form(...),
    complaint_letter: str = Form(...),
    location: str = Form(...)
):
    try:
        # Generate unique filename
        file_ext = os.path.splitext(image.filename)[1]
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)
        
        # Save image
        with open(file_path, "wb") as f:
            content = await image.read()
            f.write(content)
        
        # Load database
        db = load_db()
        
        # Create complaint entry
        complaint = {
            "id": len(db["complaints"]) + 1,
            "image_path": f"/uploads/{unique_filename}",
            "issue_description": issue_description,
            "complaint_letter": complaint_letter,
            "location": location,
            "timestamp": datetime.now().isoformat(),
            "status": "Pending"
        }
        
        db["complaints"].append(complaint)
        save_db(db)
        
        return {"message": "Complaint submitted successfully", "id": complaint["id"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error submitting complaint: {str(e)}")

@app.get("/complaints")
async def get_complaints():
    try:
        db = load_db()
        return db["complaints"]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading complaints: {str(e)}")

@app.get("/complaints/{complaint_id}")
async def get_complaint(complaint_id: int):
    try:
        db = load_db()
        complaint = next((c for c in db["complaints"] if c["id"] == complaint_id), None)
        if not complaint:
            raise HTTPException(status_code=404, detail="Complaint not found")
        return complaint
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading complaint: {str(e)}")

@app.put("/complaints/{complaint_id}/status")
async def update_complaint_status(complaint_id: int, request: StatusUpdateRequest):
    try:
        db = load_db()
        complaint = next((c for c in db["complaints"] if c["id"] == complaint_id), None)
        if not complaint:
            raise HTTPException(status_code=404, detail="Complaint not found")
        
        if request.status not in ["Pending", "In Progress", "Resolved"]:
            raise HTTPException(status_code=400, detail="Invalid status")
        
        complaint["status"] = request.status
        save_db(db)
        
        return {"message": "Status updated successfully", "complaint": complaint}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error updating status: {str(e)}")

@app.get("/")
async def root():
    return {"message": "Campus Issue Complaint System API"}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
