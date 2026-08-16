from sqlalchemy.ext.asyncio import AsyncSession
from app.models.domain import Scan

async def save_scan(db: AsyncSession, user_id: str, type_val: str, input_preview: str, result: str, confidence: float):
    try:
        new_scan = Scan(
            user_id=user_id,
            type=type_val,
            input_preview=input_preview,
            result=result,
            confidence=confidence
        )
        db.add(new_scan)
        await db.commit()
    except Exception as e:
        print(f"Error saving scan: {e}")
