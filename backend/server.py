from fastapi import FastAPI, APIRouter, HTTPException, Depends, UploadFile, File, Response, Cookie
from fastapi.security import HTTPBearer
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
import pdfplumber
import io
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT configuration
SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()

# Gemini API key
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')

# Pydantic Models
class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str
    
class User(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class BookCreate(BaseModel):
    title: str
    
class Book(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    filename: str
    total_pages: int
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
class Page(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    book_id: str
    page_number: int
    original_text: str
    simplified_text: Optional[str] = None
    
class Progress(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    book_id: str
    last_page: int
    progress_percentage: float
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class TokenData(BaseModel):
    email: Optional[str] = None

# Helper functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(access_token: str = Cookie(None)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not access_token:
        raise credentials_exception
        
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
        token_data = TokenData(email=email)
    except JWTError:
        raise credentials_exception
        
    user = await db.users.find_one({"email": token_data.email})
    if user is None:
        raise credentials_exception
    return User(**user)

def extract_text_from_pdf(file_content: bytes) -> List[str]:
    """Extract text from PDF and return list of pages"""
    pages = []
    
    with pdfplumber.open(io.BytesIO(file_content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages.append(text.strip())
            else:
                pages.append("")
    
    return pages

async def simplify_text_with_gemini(text: str) -> str:
    """Simplify text using Gemini 2.5 Pro"""
    try:
        chat = LlmChat(
            api_key=GEMINI_API_KEY,
            session_id=f"simplify-{uuid.uuid4()}",
            system_message="You are an expert at simplifying complex text. Make the text easier to understand while preserving all important information. Use simpler words, shorter sentences, and clearer structure."
        ).with_model("gemini", "gemini-2.5-pro")
        
        user_message = UserMessage(
            text=f"Please simplify the following text:\n\n{text}"
        )
        
        response = await chat.send_message(user_message)
        return response
    except Exception as e:
        logging.error(f"Error simplifying text: {e}")
        return "Error: Could not simplify text. Please try again."

# Auth Routes
@api_router.post("/auth/signup")
async def signup(user: UserCreate):
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password and create user
    hashed_password = get_password_hash(user.password)
    user_dict = {
        "id": str(uuid.uuid4()),
        "email": user.email,
        "hashed_password": hashed_password,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.users.insert_one(user_dict)
    return {"message": "User created successfully"}

@api_router.post("/auth/login")
async def login(user_login: UserLogin, response: Response):
    # Find user
    user = await db.users.find_one({"email": user_login.email})
    if not user or not verify_password(user_login.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    
    # Create access token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["email"]}, expires_delta=access_token_expires
    )
    
    # Set httpOnly cookie
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=1800,  # 30 minutes
        samesite="lax"
    )
    
    return {"message": "Login successful"}

@api_router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie(key="access_token")
    return {"message": "Logout successful"}

@api_router.get("/auth/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# Book Routes
@api_router.post("/books/upload")
async def upload_book(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    # Read file content
    file_content = await file.read()
    
    # Extract text from PDF
    try:
        pages_text = extract_text_from_pdf(file_content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error processing PDF: {str(e)}")
    
    if not pages_text:
        raise HTTPException(status_code=400, detail="No text found in PDF")
    
    # Create book record
    book_dict = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "title": file.filename.replace('.pdf', ''),
        "filename": file.filename,
        "total_pages": len(pages_text),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.books.insert_one(book_dict)
    
    # Create page records
    pages_to_insert = []
    for i, text in enumerate(pages_text):
        page_dict = {
            "id": str(uuid.uuid4()),
            "book_id": book_dict["id"],
            "page_number": i + 1,
            "original_text": text
        }
        pages_to_insert.append(page_dict)
    
    if pages_to_insert:
        await db.pages.insert_many(pages_to_insert)
    
    # Initialize progress
    progress_dict = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "book_id": book_dict["id"],
        "last_page": 1,
        "progress_percentage": 0.0,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.progress.insert_one(progress_dict)
    
    return Book(**book_dict)

@api_router.get("/books")
async def get_books(current_user: User = Depends(get_current_user)):
    books = await db.books.find({"user_id": current_user.id}).to_list(100)
    return [Book(**book) for book in books]

@api_router.get("/books/{book_id}")
async def get_book(book_id: str, current_user: User = Depends(get_current_user)):
    book = await db.books.find_one({"id": book_id, "user_id": current_user.id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return Book(**book)

@api_router.get("/books/{book_id}/pages/{page_number}")
async def get_page(
    book_id: str, 
    page_number: int, 
    current_user: User = Depends(get_current_user)
):
    # Verify book ownership
    book = await db.books.find_one({"id": book_id, "user_id": current_user.id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Get page
    page = await db.pages.find_one({"book_id": book_id, "page_number": page_number})
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    
    return Page(**page)

@api_router.post("/books/{book_id}/pages/{page_number}/simplify")
async def simplify_page(
    book_id: str, 
    page_number: int, 
    current_user: User = Depends(get_current_user)
):
    # Verify book ownership
    book = await db.books.find_one({"id": book_id, "user_id": current_user.id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Get page
    page = await db.pages.find_one({"book_id": book_id, "page_number": page_number})
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    
    # Check if already simplified
    if page.get("simplified_text"):
        return {"simplified_text": page["simplified_text"]}
    
    # Simplify text
    simplified_text = await simplify_text_with_gemini(page["original_text"])
    
    # Update page with simplified text
    await db.pages.update_one(
        {"id": page["id"]},
        {"$set": {"simplified_text": simplified_text}}
    )
    
    return {"simplified_text": simplified_text}

@api_router.put("/books/{book_id}/progress")
async def update_progress(
    book_id: str,
    page_number: int,
    current_user: User = Depends(get_current_user)
):
    # Verify book ownership
    book = await db.books.find_one({"id": book_id, "user_id": current_user.id})
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Calculate progress percentage
    progress_percentage = (page_number / book["total_pages"]) * 100
    
    # Update progress
    await db.progress.update_one(
        {"user_id": current_user.id, "book_id": book_id},
        {
            "$set": {
                "last_page": page_number,
                "progress_percentage": progress_percentage,
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
        }
    )
    
    return {"message": "Progress updated"}

@api_router.get("/books/{book_id}/progress")
async def get_progress(
    book_id: str,
    current_user: User = Depends(get_current_user)
):
    progress = await db.progress.find_one({"user_id": current_user.id, "book_id": book_id})
    if not progress:
        raise HTTPException(status_code=404, detail="Progress not found")
    return Progress(**progress)

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()