from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import GeminiTips, NotConfigured, TipsGenerator
from ..database import get_db
from ..deps import get_current_user
from ..models import Application, User
from ..schemas import TipsIn, TipsOut

router = APIRouter(prefix="/ai", tags=["ai"])


def get_tips_generator() -> TipsGenerator:
    return GeminiTips()


@router.post("/resume-tips", response_model=TipsOut)
def resume_tips(
    data: TipsIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    generator: TipsGenerator = Depends(get_tips_generator),
):
    app = db.scalar(select(Application).where(Application.id == data.application_id, Application.user_id == user.id))
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    if not (app.job_description or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Add the job description to this application first")
    try:
        text = generator.tips(app.job_description, data.resume_text)
    except NotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    except Exception:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The AI service failed. Check the server log and your API key and model name.")
    return TipsOut(tips=text)
