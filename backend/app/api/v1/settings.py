from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.llm_provider import configure_langsmith_env, get_chat_model
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.models import AppSetting, User
from app.db.mongo import mongo_store
from app.db.postgres import get_db
from app.schemas.operations import SettingsOut, SettingsUpdateRequest
from app.services.seed import reset_and_seed

router = APIRouter(tags=["Settings & Demo"])


def _get_setting(db: Session, key: str, default: str) -> str:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    return row.value if row else default


def _upsert_setting(db: Session, key: str, value: str) -> None:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value


@router.get("/settings", response_model=SettingsOut)
def get_app_settings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    settings = get_settings()
    _model, model_label = get_chat_model()
    langsmith_enabled = configure_langsmith_env()

    return SettingsOut(
        business_name=_get_setting(db, "business_name", "Fixora Home Appliance Repair (Demo)"),
        operating_hours=_get_setting(db, "operating_hours", "9:00 AM - 6:00 PM IST"),
        timezone=settings.APP_TIMEZONE,
        service_date=settings.get_service_date(),
        fixed_demo_date=settings.FIXED_DEMO_DATE or None,
        default_language=_get_setting(db, "default_language", "English"),
        notifications_enabled=_get_setting(db, "notifications_enabled", "true") == "true",
        llm_provider=settings.LLM_PROVIDER,
        llm_mode_description=model_label,
        langsmith_enabled=langsmith_enabled,
        langsmith_project=settings.LANGSMITH_PROJECT,
        mongo_mode=mongo_store.mode,
        admin_name=user.full_name,
        admin_email=user.email,
    )


@router.patch("/settings", response_model=SettingsOut)
def update_app_settings(
    payload: SettingsUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.business_name is not None:
        _upsert_setting(db, "business_name", payload.business_name)
    if payload.operating_hours is not None:
        _upsert_setting(db, "operating_hours", payload.operating_hours)
    if payload.default_language is not None:
        _upsert_setting(db, "default_language", payload.default_language)
    if payload.notifications_enabled is not None:
        _upsert_setting(db, "notifications_enabled", "true" if payload.notifications_enabled else "false")
    db.commit()
    return get_app_settings(db=db, user=user)


@router.post("/demo/reset")
def reset_demo_data(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    summary = reset_and_seed(db, include_mongo=True)
    return {"message": "Demo data reset successfully", **summary}

