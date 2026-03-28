import os
import uuid
import sqlite3
import numpy as np
import cv2
import img2pdf
import subprocess
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Bedienerabrechnung Backend")

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("uploads", exist_ok=True)

# --- Database Setup ---
def init_db():
    conn = sqlite3.connect("settlements.db")
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS settlements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operator_id TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            cash_start REAL,
            cash_end REAL,
            change_start REAL,
            change_end REAL
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS payouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            settlement_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            receipt_file TEXT NOT NULL,
            voucher_file TEXT NOT NULL,
            FOREIGN KEY(settlement_id) REFERENCES settlements(id)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- Pydantic Models ---
class Payout(BaseModel):
    amount: float
    receipt_file: str
    voucher_file: str

class SettlementRequest(BaseModel):
    operator_id: str
    date: str
    time: str
    cash_start: float
    cash_end: float
    change_start: float
    change_end: float
    payouts: List[Payout]

# --- OpenCV Document Scanner Logic ---
def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect

def four_point_transform(image, pts):
    rect = order_points(pts)
    (tl, tr, br, bl) = rect
    widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
    widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
    maxWidth = max(int(widthA), int(widthB))
    heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
    heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
    maxHeight = max(int(heightA), int(heightB))
    dst = np.array([
        [0, 0],
        [maxWidth - 1, 0],
        [maxWidth - 1, maxHeight - 1],
        [0, maxHeight - 1]], dtype="float32")
    M = cv2.getPerspectiveTransform(rect, dst)
    warped = cv2.warpPerspective(image, M, (maxWidth, maxHeight))
    return warped

def process_document(image_bytes):
    # Decode image
    nparr = np.frombuffer(image_bytes, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    original = image.copy()
    
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # 1. Sharpness/Blur Detection
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    if laplacian_var < 80:  # Threshold for blurry images
        raise ValueError(f"Bild ist zu unscharf. Bitte stellen Sie sicher, dass die Kamera fokussiert ist und fotografieren Sie neu.")

    # 2. Edge detection
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blurred, 75, 200)
    
    # 3. Find contours
    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:5]
    
    receipt_contour = None
    for c in contours:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        
        # Assume largest contour with 4 points is the receipt
        if len(approx) == 4:
            receipt_contour = approx
            break
            
    # 4. Crop and Warp perspective
    if receipt_contour is not None:
        warped = four_point_transform(original, receipt_contour.reshape(4, 2))
    else:
        raise ValueError("Es konnte kein eindeutiger Beleg (4 Ecken) erkannt werden. Bitte fotografieren Sie den Zettel auf einem kontrastreichen Untergrund.")
        
    # 5. Enhance contrast for document (adaptive thresholding)
    warped_gray = cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY)
    # Give it a "scanned" look using adaptive threshold or just CLAHE (adaptive histogram)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    enhanced = clahe.apply(warped_gray)
    
    # Encode back to JPEG
    _, encoded = cv2.imencode('.jpg', enhanced)
    return encoded.tobytes()

def convert_to_pdfa(input_pdf_path, output_pdf_path):
    # Try using Ghostscript if installed on Debian (`gs`)
    # PDF/A-3b profile via Ghostscript
    gs_cmd = [
        "gs", "-dPDFA=3", "-dBATCH", "-dNOPAUSE", 
        "-sColorConversionStrategy=UseDeviceIndependentColor", 
        "-sDEVICE=pdfwrite", "-dPDFACompatibilityPolicy=1", 
        f"-sOutputFile={output_pdf_path}", input_pdf_path
    ]
    try:
        subprocess.run(gs_cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        # Ghostscript not available or failed, fallback to standard PDF
        print("Warning: Ghostscript not installed or failed. Saved as standard PDF.")
        return False

# --- API Endpoints ---
@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    raw_bytes = await file.read()
    
    try:
        # Step 1: Process Image (Blur check, Crop, Enhance)
        processed_jpg_bytes = process_document(raw_bytes)
    except ValueError as e:
        return JSONResponse(status_code=400, content={"status": "error", "message": str(e)})
    except Exception as e:
        print("Error processing image:", e)
        return JSONResponse(status_code=500, content={"status": "error", "message": "Interner Fehler bei der Bildverarbeitung."})
        
    # Step 2: Convert to PDF memory
    pdf_bytes = img2pdf.convert(processed_jpg_bytes)
    
    file_id = str(uuid.uuid4())
    temp_pdf = f"uploads/{file_id}_temp.pdf"
    final_pdf = f"uploads/{file_id}.pdf"
    
    with open(temp_pdf, "wb") as f:
        f.write(pdf_bytes)
        
    # Step 3: Convert to PDF/A-3
    success = convert_to_pdfa(temp_pdf, final_pdf)
    if success:
        os.remove(temp_pdf)
    else:
        # Fallback to standard PDF
        os.rename(temp_pdf, final_pdf)
        
    return {"filename": f"{file_id}.pdf", "status": "success"}

@app.post("/api/settlement")
async def create_settlement(payload: SettlementRequest):
    conn = sqlite3.connect("settlements.db")
    cur = conn.cursor()
    
    try:
        cur.execute(
            "INSERT INTO settlements (operator_id, date, time, cash_start, cash_end, change_start, change_end) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (payload.operator_id, payload.date, payload.time, payload.cash_start, payload.cash_end, payload.change_start, payload.change_end)
        )
        settlement_id = cur.lastrowid
        
        for p in payload.payouts:
            cur.execute(
                "INSERT INTO payouts (settlement_id, amount, receipt_file, voucher_file) VALUES (?, ?, ?, ?)",
                (settlement_id, p.amount, p.receipt_file, p.voucher_file)
            )
            
        conn.commit()
    except Exception as e:
        conn.rollback()
        return {"status": "error", "message": str(e)}
    finally:
        conn.close()
        
    return {"status": "success", "settlement_id": settlement_id}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3000)
