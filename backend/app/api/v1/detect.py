import os
import shutil
import tempfile
import asyncio
import subprocess
import base64
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from groq import AsyncGroq

from app.database.connection import get_db
from app.models.domain import Profile, Scan
from app.schemas.scan import DetectTextRequest, DetectImageUrlRequest, DetectFakeNewsRequest, DetectUrlRequest
from app.middleware.auth import get_current_user_and_set_state
from app.middleware.rate_limit import limiter, detect_limit_func, video_limit_func
from app.config.settings import settings
from app.utils.text_analysis import analyze_text
from app.utils.parse_ai import parse_ai_response
from app.utils.save_scan import save_scan

router = APIRouter()
groq_client = AsyncGroq(api_key=settings.groq_api_key)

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
        
    statistical = analyze_text(text)
    llm_data = None
    
    try:
        completion = await groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert AI content detector. Analyze writing style, not just content.\nLook for: uniform sentence structure, lack of personal voice, overuse of transition words,\ngeneric phrasing, absence of typos/colloquialisms, and overly formal tone.\nBe conservative - only mark as AI if you see clear patterns."
                },
                {
                    "role": "user",
                    "content": f'Analyze this text for AI generation indicators:\n\n"{text[:3000]}"\n\nStatistical pre-analysis found:\n- Sentence length variance: {statistical["metrics"]["burstiness"]["meaning"]}\n- Vocabulary pattern: {statistical["metrics"]["vocabulary"]["meaning"]}\n- AI phrases detected: {statistical["metrics"]["patterns"]["patternsFound"]}\n- Preliminary AI score: {statistical["scores"]["aiScore"]}%\n\nRespond ONLY with JSON:\n{{\n  "llmAiScore": number 0-100,\n  "reason": "2-3 sentence explanation",\n  "highlights": [\n    {{\n      "phrase": "exact phrase",\n      "reason": "why AI-like",\n      "severity": "high|medium|low"\n    }}\n  ]\n}}'
                }
            ],
            temperature=0.1,
            max_tokens=1500
        )
        llm_data = parse_ai_response(completion.choices[0].message.content)
    except Exception as e:
        print(f"LLM analysis failed: {e}")
        
    stat_weight = 0.4
    llm_weight = 0.6
    
    if llm_data and "llmAiScore" in llm_data:
        final_ai_score = round(statistical["scores"]["aiScore"] * stat_weight + float(llm_data["llmAiScore"]) * llm_weight)
        final_human_score = 100 - final_ai_score
        agreement = 100 - abs(statistical["scores"]["aiScore"] - float(llm_data["llmAiScore"]))
        confidence = round((agreement + abs(final_ai_score - 50)) / 2)
    else:
        final_ai_score = statistical["scores"]["aiScore"]
        final_human_score = statistical["scores"]["humanScore"]
        confidence = statistical["scores"]["confidence"]
        
    result = "ai" if final_ai_score >= 50 else "human"
    confidence = min(95, confidence)
    
    reason = llm_data.get("reason") if llm_data else f"Statistical analysis indicates {'AI-generated' if result == 'ai' else 'human-written'} content based on writing patterns."
    highlights = llm_data.get("highlights", []) if llm_data else []
    
    response = {
        "result": result,
        "confidence": confidence,
        "aiScore": final_ai_score,
        "humanScore": final_human_score,
        "reason": reason,
        "highlights": highlights,
        "methodology": {
            "statistical": {
                "aiScore": statistical["scores"]["aiScore"],
                "burstiness": statistical["metrics"]["burstiness"]["meaning"],
                "vocabulary": statistical["metrics"]["vocabulary"]["meaning"],
                "patternsFound": statistical["metrics"]["patterns"]["patternsFound"]
            },
            "llm": {"aiScore": llm_data["llmAiScore"]} if llm_data and "llmAiScore" in llm_data else None,
            "note": "Combined statistical + AI analysis. Results are probabilistic, not definitive."
        },
        "originalText": text
    }
    
    await save_scan(db, current_user.id, "text", text[:100], result, confidence)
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
    
    async with httpx.AsyncClient() as client:
        files = {'media': (image.filename, image_bytes, image.content_type)}
        data = {
            'models': 'genai',
            'api_user': settings.sightengine_user,
            'api_secret': settings.sightengine_secret
        }
        se_response = await client.post('https://api.sightengine.com/1.0/check.json', data=data, files=files, timeout=30.0)
        
    se_data = se_response.json()
    ai_score = round(se_data.get('type', {}).get('ai_generated', 0) * 100)
    human_score = 100 - ai_score
    result = "ai" if ai_score >= 50 else "human"
    confidence = max(ai_score, human_score)
    
    base64_image = base64.b64encode(image_bytes).decode('utf-8')
    indicators = []
    explanation = ""
    
    try:
        completion = await groq_client.chat.completions.create(
            model="llama-3.2-11b-vision-preview", # Using vision model available on Groq
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image.content_type};base64,{base64_image}"
                            }
                        },
                        {
                            "type": "text",
                            "text": f'Analyze this image for AI generation artifacts.\n\nAI score: {ai_score}%\n\nRespond ONLY with JSON:\n{{\n  "explanation": "2 sentence explanation",\n  "indicators": [\n    {{\n      "label": "short label",\n      "detail": "one sentence",\n      "type": "suspicious" or "normal"\n    }}\n  ]\n}}'
                        }
                    ]
                }
            ],
            temperature=0.1,
            max_tokens=800
        )
        parsed = parse_ai_response(completion.choices[0].message.content)
        indicators = parsed.get("indicators", []) if parsed else []
        explanation = parsed.get("explanation", "") if parsed else ""
    except Exception as e:
        print(f"Groq vision error: {e}")
        
    await save_scan(db, current_user.id, "image", f"Image: {image.filename}", result, confidence)
    
    return {
        "result": result,
        "confidence": confidence,
        "aiScore": ai_score,
        "humanScore": human_score,
        "reason": f"AI generation probability: {ai_score}%",
        "explanation": explanation,
        "indicators": indicators
    }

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
        
    image_bytes = base64.b64decode(body.base64)
    
    async with httpx.AsyncClient() as client:
        files = {'media': (body.filename, image_bytes, body.mimeType)}
        data = {
            'models': 'genai',
            'api_user': settings.sightengine_user,
            'api_secret': settings.sightengine_secret
        }
        se_response = await client.post('https://api.sightengine.com/1.0/check.json', data=data, files=files, timeout=30.0)
        
    se_data = se_response.json()
    ai_score = round(se_data.get('type', {}).get('ai_generated', 0) * 100)
    human_score = 100 - ai_score
    result = "ai" if ai_score >= 50 else "human"
    confidence = max(ai_score, human_score)
    
    indicators = []
    explanation = ""
    
    try:
        completion = await groq_client.chat.completions.create(
            model="llama-3.2-11b-vision-preview",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{body.mimeType};base64,{body.base64}"
                            }
                        },
                        {
                            "type": "text",
                            "text": f'Analyze this image for AI generation artifacts.\n\nAI score: {ai_score}%\n\nRespond ONLY with JSON:\n{{\n  "explanation": "2 sentence explanation",\n  "indicators": [\n    {{\n      "label": "short label",\n      "detail": "one sentence",\n      "type": "suspicious" or "normal"\n    }}\n  ]\n}}'
                        }
                    ]
                }
            ],
            temperature=0.1,
            max_tokens=600
        )
        parsed = parse_ai_response(completion.choices[0].message.content)
        indicators = parsed.get("indicators", []) if parsed else []
        explanation = parsed.get("explanation", "") if parsed else ""
    except Exception as e:
        print(f"Groq vision error: {e}")
        
    await save_scan(db, current_user.id, "image", "Image from extension", result, confidence)
    
    return {
        "result": result,
        "confidence": confidence,
        "aiScore": ai_score,
        "humanScore": human_score,
        "explanation": explanation,
        "indicators": indicators
    }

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
        
    fact_check_results = []
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                'https://factchecktools.googleapis.com/v1alpha1/claims:search',
                params={
                    'query': claim,
                    'key': settings.google_fact_check_key,
                    'languageCode': 'en'
                },
                timeout=30.0
            )
            fact_check_results = resp.json().get('claims', [])
    except Exception as e:
        print(f"Google Fact Check error: {e}")
        
    fact_check_text = "No fact checks found"
    if fact_check_results:
        fact_check_text = ", ".join(
            [f'"{c.get("text")}" - rated "{c.get("claimReview", [{}])[0].get("textualRating")}" by {c.get("claimReview", [{}])[0].get("publisher", {}).get("name")}' for c in fact_check_results[:3]]
        )
        
    try:
        completion = await groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": "You are a fake news detection expert. Analyze claims for credibility."
                },
                {
                    "role": "user",
                    "content": f'Analyze this news claim for credibility: "{claim}"\n\nFact check data found: {fact_check_text}\n\nRespond ONLY with JSON:\n{{\n  "verdict": "true" or "false" or "misleading" or "unverified",\n  "credibilityScore": number 0-100,\n  "reason": "2-3 sentence explanation",\n  "sources": ["source1", "source2"],\n  "flags": ["flag1", "flag2"]\n}}'
                }
            ],
            temperature=0.1,
            max_tokens=400
        )
        data = parse_ai_response(completion.choices[0].message.content)
    except Exception as e:
        print(f"Fake news LLM error: {e}")
        data = None
        
    result_val = "human" if data and data.get("verdict") == "true" else "ai"
    confidence = data.get("credibilityScore", 50) if data else 50
    
    await save_scan(db, current_user.id, "text", f"News: {claim[:80]}", result_val, confidence)
    
    fact_checks = []
    for c in fact_check_results[:3]:
        review = c.get("claimReview", [{}])[0]
        fact_checks.append({
            "claim": c.get("text"),
            "rating": review.get("textualRating", "Unknown"),
            "publisher": review.get("publisher", {}).get("name", "Unknown"),
            "url": review.get("url", "")
        })
        
    return {
        "verdict": data.get("verdict") if data else "unverified",
        "credibilityScore": data.get("credibilityScore") if data else 50,
        "reason": data.get("reason") if data else "Failed to analyze claim",
        "sources": data.get("sources", []) if data else [],
        "flags": data.get("flags", []) if data else [],
        "factChecks": fact_checks
    }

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
            
        import re
        clean_text = re.sub(r'<(script|style|noscript)[^>]*>[\s\S]*?</\1>', '', html, flags=re.IGNORECASE)
        clean_text = re.sub(r'<!--[\s\S]*?-->', '', clean_text)
        clean_text = re.sub(r'</(p|div|h1|h2|h3|h4|h5|h6|li|tr|header|footer|aside|nav)>', '\n', clean_text, flags=re.IGNORECASE)
        clean_text = re.sub(r'<[^>]+>', ' ', clean_text)
        clean_text = clean_text.replace('&nbsp;', ' ').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&').replace('&quot;', '"').replace('&#39;', "'")
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        if len(clean_text) < 50:
            raise HTTPException(status_code=400, detail="Webpage text content is too short for accurate detection.")
            
        statistical = analyze_text(clean_text)
        llm_data = None
        
        try:
            completion = await groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert AI content detector. Analyze writing style, not just content.\nLook for: uniform sentence structure, lack of personal voice, overuse of transition words,\ngeneric phrasing, absence of typos/colloquialisms, and overly formal tone.\nBe conservative - only mark as AI if you see clear patterns."
                    },
                    {
                        "role": "user",
                        "content": f'Analyze this text for AI generation indicators:\n\n"{clean_text[:3000]}"\n\nStatistical pre-analysis found:\n- Sentence length variance: {statistical["metrics"]["burstiness"]["meaning"]}\n- Vocabulary pattern: {statistical["metrics"]["vocabulary"]["meaning"]}\n- AI phrases detected: {statistical["metrics"]["patterns"]["patternsFound"]}\n- Preliminary AI score: {statistical["scores"]["aiScore"]}%\n\nRespond ONLY with JSON:\n{{\n  "llmAiScore": number 0-100,\n  "reason": "2-3 sentence explanation",\n  "highlights": [\n    {{\n      "phrase": "exact phrase",\n      "reason": "why AI-like",\n      "severity": "high|medium|low"\n    }}\n  ]\n}}'
                    }
                ],
                temperature=0.1,
                max_tokens=1500
            )
            llm_data = parse_ai_response(completion.choices[0].message.content)
        except Exception as e:
            print(f"LLM url analysis failed: {e}")
            
        stat_weight = 0.4
        llm_weight = 0.6
        
        if llm_data and "llmAiScore" in llm_data:
            final_ai_score = round(statistical["scores"]["aiScore"] * stat_weight + float(llm_data["llmAiScore"]) * llm_weight)
            final_human_score = 100 - final_ai_score
            agreement = 100 - abs(statistical["scores"]["aiScore"] - float(llm_data["llmAiScore"]))
            confidence = round((agreement + abs(final_ai_score - 50)) / 2)
        else:
            final_ai_score = statistical["scores"]["aiScore"]
            final_human_score = statistical["scores"]["humanScore"]
            confidence = statistical["scores"]["confidence"]
            
        result_val = "ai" if final_ai_score >= 50 else "human"
        confidence = min(95, confidence)
        
        await save_scan(db, current_user.id, "text", f"URL: {url}", result_val, confidence)
        
        return {
            "result": result_val,
            "confidence": confidence,
            "aiScore": final_ai_score,
            "humanScore": final_human_score,
            "reason": llm_data.get("reason") if llm_data else f"Statistical analysis indicates {'AI-generated' if result_val == 'ai' else 'human-written'}",
            "highlights": llm_data.get("highlights", []) if llm_data else [],
            "methodology": {
                "statistical": {
                    "aiScore": statistical["scores"]["aiScore"]
                },
                "llm": {"aiScore": llm_data["llmAiScore"]} if llm_data and "llmAiScore" in llm_data else None,
                "note": "Combined statistical + AI analysis from URL content."
            },
            "originalText": clean_text[:500] + "..." if len(clean_text) > 500 else clean_text
        }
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
        
    frame_results = []
    
    if video:
        temp_dir = tempfile.mkdtemp(prefix="unveil-")
        video_path = os.path.join(temp_dir, "input.mp4")
        frames_dir = os.path.join(temp_dir, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        
        try:
            with open(video_path, "wb") as f:
                f.write(await video.read())
                
            subprocess.run([
                "ffmpeg", "-i", video_path, "-vframes", "6", 
                "-vf", "scale=640:-1", os.path.join(frames_dir, "frame-%d.jpg")
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            frame_files = [f for f in os.listdir(frames_dir) if f.endswith(".jpg")]
            
            for frame_file in frame_files:
                with open(os.path.join(frames_dir, frame_file), "rb") as f:
                    base64_frame = base64.b64encode(f.read()).decode('utf-8')
                    
                try:
                    completion = await groq_client.chat.completions.create(
                        model="llama-3.2-11b-vision-preview",
                        messages=[{
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64_frame}"}},
                                {"type": "text", "text": "Respond ONLY with JSON:\n{\n  \"aiScore\": number,\n  \"humanScore\": number,\n  \"isAI\": true or false\n}"}
                            ]
                        }],
                        temperature=0.1,
                        max_tokens=100
                    )
                    parsed = parse_ai_response(completion.choices[0].message.content)
                    if parsed:
                        ai = float(parsed.get("aiScore", 0))
                        human = float(parsed.get("humanScore", 0))
                        if ai <= 1 and human <= 1 and (ai > 0 or human > 0):
                            ai *= 100
                            human *= 100
                        is_ai = bool(parsed.get("isAI"))
                        if is_ai:
                            final_ai = max(ai, human)
                            final_human = min(ai, human)
                        else:
                            final_human = max(ai, human)
                            final_ai = min(ai, human)
                            
                        if final_ai + final_human == 0:
                            final_ai = 90 if is_ai else 10
                            final_human = 10 if is_ai else 90
                        else:
                            total = final_ai + final_human
                            final_ai = round((final_ai / total) * 100)
                            final_human = 100 - final_ai
                            
                        frame_results.append({"aiScore": final_ai, "humanScore": final_human, "isAI": is_ai})
                except Exception as e:
                    print(f"Frame analysis error: {e}")
        except Exception as e:
            print(f"Video processing error (is ffmpeg installed?): {e}")
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            
    if url and not video:
        try:
            async with httpx.AsyncClient() as client:
                params = {
                    'stream_url': url,
                    'models': 'genai',
                    'api_user': settings.sightengine_user,
                    'api_secret': settings.sightengine_secret
                }
                resp = await client.get('https://api.sightengine.com/1.0/video/check-sync.json', params=params, timeout=60.0)
                frames = resp.json().get('frames', [])
                for f in frames:
                    ai_gen = f.get('type', {}).get('ai_generated', 0)
                    frame_results.append({
                        "aiScore": round(ai_gen * 100),
                        "humanScore": round((1 - ai_gen) * 100),
                        "isAI": ai_gen > 0.5
                    })
        except Exception as e:
            print(f"URL video analysis error: {e}")
            
    if not frame_results:
        raise HTTPException(status_code=400, detail="Could not analyze video. Try a shorter clip under 30 seconds.")
        
    avg_ai_score = sum(f["aiScore"] for f in frame_results) / len(frame_results)
    ai_frames_count = sum(1 for f in frame_results if f["isAI"])
    
    result_val = "ai" if avg_ai_score >= 50 else "human"
    confidence = max(avg_ai_score, 100 - avg_ai_score)
    
    input_prev = f"Video: {video.filename}" if video else f"URL: {url[:80]}"
    await save_scan(db, current_user.id, "video", input_prev, result_val, confidence)
    
    return {
        "result": result_val,
        "confidence": round(confidence),
        "aiScore": round(avg_ai_score),
        "humanScore": round(100 - avg_ai_score),
        "reason": f"Analyzed {len(frame_results)} frames",
        "totalFrames": len(frame_results),
        "aiFrames": ai_frames_count
    }
