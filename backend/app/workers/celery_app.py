from app.core.config import settings

try:
    from celery import Celery  # type: ignore
except ImportError:  # pragma: no cover
    Celery = None


def create_celery_app():
    if Celery is None or not settings.CELERY_BROKER_URL:
        return None
    celery = Celery(
        "nexus_hrms",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_RESULT_BACKEND or settings.CELERY_BROKER_URL,
    )
    celery.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
    )
    return celery


celery_app = create_celery_app()
