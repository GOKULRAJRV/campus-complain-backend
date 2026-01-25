# Campus Issue Complaint System - Backend

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up Gemini API key:
   - Get your free API key from: https://makersuite.google.com/app/apikey
   - Set it as an environment variable:
     ```bash
     # Windows PowerShell
     $env:GEMINI_API_KEY="your_api_key_here"
     
     # Linux/Mac
     export GEMINI_API_KEY="your_api_key_here"
     ```
   - Or create a `.env` file (not included in repo for security)

3. Run the server:
```bash
python main.py
```

Or using uvicorn directly:
```bash
uvicorn main:app --reload
```

The API will be available at `http://localhost:8000`

## API Endpoints

- `POST /generate-complaint` - Generate complaint letter using Gemini
- `POST /submit-complaint` - Submit a new complaint with image
- `GET /complaints` - Get all complaints
- `GET /complaints/{id}` - Get a specific complaint
- `PUT /complaints/{id}/status` - Update complaint status

## Storage

- Images are stored in `uploads/` directory
- Complaint data is stored in `database.json`
