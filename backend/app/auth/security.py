import jwt
import bcrypt
from datetime import datetime, timedelta, timezone
from app.config.settings import settings

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Handle cases where password might be stored as string vs bytes
    password_bytes = plain_password.encode('utf-8')
    # If the hash in the DB doesn't have the $2b$ prefix (Node.js bcrypt often uses $2a$ or $2b$), bcrypt can handle it.
    hash_bytes = hashed_password.encode('utf-8') if isinstance(hashed_password, str) else hashed_password
    try:
        return bcrypt.checkpw(password_bytes, hash_bytes)
    except ValueError:
        # Some older bcrypt hashes might cause ValueError in python bcrypt
        return False

def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(pwd_bytes, salt)
    return hashed_password.decode('utf-8')

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    # Expire in 7 days to match Express backend
    expire = datetime.now(timezone.utc) + timedelta(days=7)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret, algorithm="HS256")
    return encoded_jwt
