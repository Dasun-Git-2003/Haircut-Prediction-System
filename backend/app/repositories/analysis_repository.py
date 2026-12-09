from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import Optional
from app.models.analysis import AnalysisSession, FaceAnalysis, HairProfile

class AnalysisRepository:
    def __init__(self, db: AsyncSession):
        self.db = db
        
    async def get_by_id(self, id: str) -> Optional[AnalysisSession]:
        from sqlalchemy.orm import selectinload
        stmt = select(AnalysisSession).where(AnalysisSession.id == id).options(
            selectinload(AnalysisSession.face_analysis),
            selectinload(AnalysisSession.hair_profile)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

        
    async def create_session(self, session: AnalysisSession) -> AnalysisSession:
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session
