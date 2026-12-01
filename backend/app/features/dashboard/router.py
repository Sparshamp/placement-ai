from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.features.dashboard import service
from app.shared.auth.dependencies import get_current_student

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def overview(student=Depends(get_current_student)):
    return service.get_overview(student["student_id"])


@router.post("/resume")
def upload_resume(resume: UploadFile = File(...), student=Depends(get_current_student)):
    return service.save_resume(student["student_id"], resume)


@router.get("/resume")
def download_resume(student=Depends(get_current_student)):
    body, content_type, filename = service.download_resume(student["student_id"])
    return Response(
        content=body,
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
