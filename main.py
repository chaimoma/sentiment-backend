from fastapi import FastAPI
import os 
import requests
from pydantic import BaseModel
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from typing import Annotated
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext


# 1. CONFIGURATION
load_dotenv()

# --- Hugging Face Config ---
HF_API_KEY = os.getenv('HF_API_KEY')
MODEL_API_URL = "https://router.huggingface.co/hf-inference/models/nlptown/bert-base-multilingual-uncased-sentiment"
headers = {
    "Authorization": f"Bearer {HF_API_KEY}", 
}

# --- Security Config ---
# gettingsecret key by running ' openssl rand -hex 32 ' in terminal
SECRET_KEY = "12caf03bc3aa13e269898645e4dadb2e285e0dc830cdd982344d3fd8e3c2874e"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# the "guard" that checks for a token
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")
 
# 2. HELPER FUNCTIONS
## --- Sentiment Helpers ---
def query(payload):
    response = requests.post(MODEL_API_URL, headers=headers, json=payload)
    return response.json()

def encod_label(label:str):
    stars=int(label.split()[0])
   
    if stars <= 2:
        return "negatif"
    elif stars == 3:
        return "neutre"
    else:
        return "positif"

# --- FIX: Changed DB structure to be a dictionary of users ---
fake_users_db = {
    "chaima": {
        "username": "chaima",
        "hashed_password": "$2b$12$WK1fJ18sL8Qnevli9CDQZ./pQGLg9ALa1.IUQSZ0FxZeT92la26yu"
    }
    
}

# --- Security Helpers ---
def verify_password(plain_password, hashed_password):
    # We must encode both to bytes for bcrypt
    password_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    
    # This checks the password
    return bcrypt.checkpw(password_bytes, hashed_bytes)
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    # --- FIX: Using uppercase constant variables ---
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM) 
    return encoded_jwt
def get_user(username: str):
    if username in fake_users_db:
        return fake_users_db[username]
    return None


# 3. PYDANTIC MODELS (Data Rules)


class textinput(BaseModel):
    text: str


# 4. FASTAPI APP & ENDPOINTS


app = FastAPI()

@app.get('/')
def test():
    return {"message": "FINAAA AAAA CHAIMAAAAAAA"}

@app.post("/login")
def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()]
):
    
    user = get_user(form_data.username) 
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user["username"]}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/predict")
# --- CRITICAL FIX 1: Added the security "guard" ---
def test_huggingface(
    input_data: textinput,
    token: Annotated[str, Depends(oauth2_scheme)] # This line protects the endpoint
):
    
    data = query({"inputs": input_data.text})
    
    if isinstance(data, dict) and data.get("error"):
        return {"error": data["error"]}
    try:
        label = data[0][0]['label']
        emotion = encod_label(label)
        return {
           "text": input_data.text,
           "sentiment": emotion,
           "original_label": label
        }
    except (TypeError, IndexError, KeyError):
        return {"error": "failed to parse hugging face response", "raw_data": data}
