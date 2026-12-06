import base64
import re
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.connection import get_db
from app.models.domain import Profile, Scan
from app.schemas.scan import DetectTextRequest, DetectImageUrlRequest, DetectFakeNewsRequest, DetectUrlRequest
from app.middleware.auth import get_current_user_and_set_state
from app.middleware.rate_limit import limiter, detect_limit_func, video_limit_func
from app.config.settings import settings
from app.utils.fact_checker import verify_claim_pipeline
from app.utils.llm_text_detector import run_text_detection_pipeline
from app.utils.save_scan import save_scan
from app.utils.vision_detector import analyze_image_bytes, analyze_video_input

router = APIRouter()

@router.post("/text")
@limiter.limit(detect_limit_func)
async def detect_text(
    request: Request,
    body: DetectTextRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    text = body.text
    if not text:
        raise HTTPException(status_code=400, detail="No text provided")
    if len(text) < 50:
        raise HTTPException(status_code=400, detail="Text too short. Minimum 50 characters for accurate detection.")

    response = await run_text_detection_pipeline(text)
    await save_scan(db, current_user.id, "text", text[:100], response["result"], response["confidence"])
    return response

@router.post("/image")
@limiter.limit(detect_limit_func)
async def detect_image(
    request: Request,
    image: UploadFile = File(...),
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    if not image:
        raise HTTPException(status_code=400, detail="No image provided")

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image provided")

    response = await analyze_image_bytes(
        image_bytes=image_bytes,
        filename=image.filename or "image.jpg",
        mime_type=image.content_type or "image/jpeg",
        include_reason=True,
    )
    await save_scan(db, current_user.id, "image", f"Image: {image.filename}", response["result"], response["confidence"])
    return response

@router.post("/image-url")
@limiter.limit(detect_limit_func)
async def detect_image_url(
    request: Request,
    body: DetectImageUrlRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    if not body.base64:
        raise HTTPException(status_code=400, detail="No image data provided")

    try:
        image_bytes = base64.b64decode(body.base64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 image data")

    response = await analyze_image_bytes(
        image_bytes=image_bytes,
        filename=body.filename or "image.jpg",
        mime_type=body.mimeType or "image/jpeg",
        include_reason=False,
    )
    await save_scan(db, current_user.id, "image", "Image from extension", response["result"], response["confidence"])
    return response

@router.post("/fakenews")
@limiter.limit(detect_limit_func)
async def detect_fakenews(
    request: Request,
    body: DetectFakeNewsRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    claim = body.claim
    if not claim or not claim.strip():
        raise HTTPException(status_code=400, detail="No claim provided")

    response = await verify_claim_pipeline(claim.strip())
    result_val = "human" if response["verdict"] == "true" else "ai"
    await save_scan(db, current_user.id, "text", f"News: {claim[:80]}", result_val, response["credibilityScore"])
    return response

@router.get("/history")
async def get_history(request: Request, current_user: Profile = Depends(get_current_user_and_set_state), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Scan).where(Scan.user_id == current_user.id).order_by(Scan.created_at.desc()))
    scans = result.scalars().all()
    return scans

@router.post("/url")
@limiter.limit(detect_limit_func)
async def detect_url(
    request: Request,
    body: DetectUrlRequest,
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    url = body.url
    if not url:
        raise HTTPException(status_code=400, detail="No URL provided")
        
    try:
        async with httpx.AsyncClient() as client:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
            }
            url_resp = await client.get(url, headers=headers, timeout=15.0)
            html = url_resp.text
            
        clean_text = re.sub(r'<(script|style|noscript)[^>]*>[\s\S]*?</\1>', '', html, flags=re.IGNORECASE)
        clean_text = re.sub(r'<!--[\s\S]*?-->', '', clean_text)
        clean_text = re.sub(r'</(p|div|h1|h2|h3|h4|h5|h6|li|tr|header|footer|aside|nav)>', '\n', clean_text, flags=re.IGNORECASE)
        clean_text = re.sub(r'<[^>]+>', ' ', clean_text)
        clean_text = clean_text.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&').replace('&quot;', '"').replace('&#39;', "'")
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        if len(clean_text) < 50:
            raise HTTPException(status_code=400, detail="Webpage text content is too short for accurate detection.")

        preview_text = clean_text[:500] + "..." if len(clean_text) > 500 else clean_text
        response = await run_text_detection_pipeline(
            clean_text,
            original_text=preview_text,
            methodology_note="Combined local distilgpt2 statistical + Groq AI analysis from URL content.",
        )

        await save_scan(db, current_user.id, "text", f"URL: {url}", response["result"], response["confidence"])
        return response
    except HTTPException:
        raise
    except Exception as e:
        print(f"URL detection error: {e}")
        raise HTTPException(status_code=500, detail="URL detection failed")

@router.post("/video")
@limiter.limit(video_limit_func)
async def detect_video(
    request: Request,
    video: UploadFile = File(None),
    url: str = Form(None),
    current_user: Profile = Depends(get_current_user_and_set_state),
    db: AsyncSession = Depends(get_db)
):
    if not url and not video:
        raise HTTPException(status_code=400, detail="No video file or URL provided")

    video_bytes = await video.read() if video else None
    response = await analyze_video_input(
        video_bytes=video_bytes,
        filename=video.filename if video else None,
        url=url,
    )

    input_prev = f"Video: {video.filename}" if video else f"URL: {url[:80]}"
    await save_scan(db, current_user.id, "video", input_prev, response["result"], response["confidence"])
    return response
