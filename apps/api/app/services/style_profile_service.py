import json
from uuid import uuid4

from fastapi import UploadFile

from app.agents.style_graph import mira_graph
from app.repositories.profile_repository import profile_repository
from app.schemas.style import ProfileRunResponse, Questionnaire, TraceEvent
from app.services.image_analysis_service import image_analysis_service
from app.services.storage_service import storage_service


class StyleProfileService:
    async def create_profile(self, upload: UploadFile, questionnaire: Questionnaire) -> ProfileRunResponse:
        image_asset = await storage_service.store_face_image(upload)
        image_signals = await image_analysis_service.analyze(image_asset, questionnaire)
        session_id = uuid4()

        final_state = await mira_graph.ainvoke(
            {
                "session_id": session_id,
                "questionnaire": questionnaire,
                "image_asset": image_asset,
                "image_signals": image_signals,
                "trace": [],
            }
        )

        trace = [TraceEvent.model_validate(item) for item in final_state.get("trace", [])]
        response = ProfileRunResponse(
            session_id=session_id,
            image_asset=image_asset,
            image_signals=image_signals,
            profile=final_state["qa_writer_agent"].style_profile,
            trace=trace,
        )
        await profile_repository.save_profile_run(response, questionnaire)
        return response

    @staticmethod
    def parse_questionnaire(raw: str) -> Questionnaire:
        return Questionnaire.model_validate(json.loads(raw))


style_profile_service = StyleProfileService()
