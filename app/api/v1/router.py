from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.ai import router as ai_router
from app.api.v1.auth import router as auth_router
from app.api.v1.code import router as code_router
from app.api.v1.courses import router as courses_router
from app.api.v1.discussions import router as discussions_router
from app.api.v1.flashcards import router as flashcards_router
from app.api.v1.focus import router as focus_router
from app.api.v1.gamification import router as gamification_router
from app.api.v1.interviews import router as interviews_router
from app.api.v1.learning_paths import router as learning_paths_router
from app.api.v1.lessons import router as lessons_router
from app.api.v1.notes import router as notes_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.portfolio import router as portfolio_router
from app.api.v1.progress import router as progress_router
from app.api.v1.quizzes import router as quizzes_router
from app.api.v1.rag import router as rag_router
from app.api.v1.srs import router as srs_router
from app.api.v1.users import router as users_router
from app.api.v1.voice_interview import router as voice_interview_router

api_v1_router = APIRouter()
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(courses_router)
api_v1_router.include_router(learning_paths_router)
api_v1_router.include_router(lessons_router)
api_v1_router.include_router(progress_router)
api_v1_router.include_router(quizzes_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(srs_router)
api_v1_router.include_router(code_router)
api_v1_router.include_router(gamification_router)
api_v1_router.include_router(flashcards_router)
api_v1_router.include_router(notes_router)
api_v1_router.include_router(interviews_router)
api_v1_router.include_router(focus_router)
api_v1_router.include_router(discussions_router)
api_v1_router.include_router(portfolio_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(voice_interview_router)
api_v1_router.include_router(rag_router)
