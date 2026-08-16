from pydantic import BaseModel
from typing import Optional

class DetectTextRequest(BaseModel):
    text: str

class DetectImageUrlRequest(BaseModel):
    base64: str
    mimeType: Optional[str] = 'image/jpeg'
    filename: Optional[str] = 'image.jpg'

class DetectFakeNewsRequest(BaseModel):
    claim: str

class DetectUrlRequest(BaseModel):
    url: str
