import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.employee import (
    BulkEmployeeActionRequest,
    DesignationCreate,
    DesignationOut,
    EmployeeChangeManagerRequest,
    EmployeeCreate,
    EmployeeDetailOut,
    EmployeeDocumentOut,
    EmployeeOffboardRequest,
    EmployeePromoteRequest,
    EmployeeStatusChangeRequest,
    EmployeeSummaryOut,
    EmployeeTransferRequest,
    EmployeeUpdate,
    EmployeeVerifyRequest,
    ExcelImportResult,
)
from app.services import employee_service as emp_svc

router = APIRouter(prefix="/employees", tags=["Employees & Profiles"])


@router.get("/designations", response_model=List[DesignationOut])
def list_designations(
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:view")),
    db: Session = Depends(get_db),
):
    rows = emp_svc.list_designations(db, auth_ctx.organization_id)
    return [DesignationOut.model_validate(r) for r in rows]


@router.post("/designations", response_model=DesignationOut, status_code=201)
def create_designation(
    payload: DesignationCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:create")),
    db: Session = Depends(get_db),
):
    row = emp_svc.create_designation(
        db,
        org_id=auth_ctx.organization_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
    )
    return DesignationOut.model_validate(row)


@router.get("/import-template")
def download_import_template(
    _auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:import")),
):
    content = emp_svc.generate_employee_import_template()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="nexus_employee_import_template.xlsx"'},
    )


@router.post("/import", response_model=ExcelImportResult)
async def import_employees_excel(
    request: Request,
    file: UploadFile = File(...),
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:import")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return emp_svc.import_employees_from_excel(
        db,
        auth_ctx=auth_ctx,
        file_bytes=content,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/bulk", response_model=MessageResponse)
def bulk_employee_operation(
    payload: BulkEmployeeActionRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    count = emp_svc.execute_bulk_employee_action(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return MessageResponse(message=f"Bulk operation '{payload.operation}' applied to {count} employee(s).")


@router.get("", response_model=PaginatedResponse[EmployeeSummaryOut])
def list_employees(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    department_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    employment_status: Optional[str] = None,
    employment_type: Optional[str] = None,
    sort_by: str = "joining_date",
    sort_dir: str = "desc",
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:view")),
    db: Session = Depends(get_db),
):
    items, total = emp_svc.list_employees(
        db,
        auth_ctx=auth_ctx,
        page=page,
        page_size=page_size,
        search=search,
        department_id=department_id,
        location_id=location_id,
        employment_status=employment_status,
        employment_type=employment_type,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )
    return PaginatedResponse.build(items, total=total, page=page, page_size=page_size)


@router.post("", response_model=EmployeeDetailOut, status_code=201)
def create_employee(
    payload: EmployeeCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:create")),
    db: Session = Depends(get_db),
):
    return emp_svc.create_employee(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.get("/{employee_id}", response_model=EmployeeDetailOut)
def get_employee(
    employee_id: uuid.UUID,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:view")),
    db: Session = Depends(get_db),
):
    return emp_svc.get_employee_detail(db, auth_ctx=auth_ctx, employee_id=employee_id)


@router.patch("/{employee_id}", response_model=EmployeeDetailOut)
def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.update_employee(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/{employee_id}/transfer", response_model=EmployeeDetailOut)
def transfer_employee(
    employee_id: uuid.UUID,
    payload: EmployeeTransferRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.transfer_employee(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/promote", response_model=EmployeeDetailOut)
def promote_employee(
    employee_id: uuid.UUID,
    payload: EmployeePromoteRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.promote_employee(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/manager", response_model=EmployeeDetailOut)
def change_manager(
    employee_id: uuid.UUID,
    payload: EmployeeChangeManagerRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.change_employee_manager(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/status", response_model=EmployeeDetailOut)
def change_status(
    employee_id: uuid.UUID,
    payload: EmployeeStatusChangeRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.change_employee_status(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/verify", response_model=EmployeeDetailOut)
def verify_employee(
    employee_id: uuid.UUID,
    payload: EmployeeVerifyRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    return emp_svc.verify_employee_profile(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/offboard", response_model=EmployeeDetailOut)
def offboard_employee(
    employee_id: uuid.UUID,
    payload: EmployeeOffboardRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:delete")),
    db: Session = Depends(get_db),
):
    return emp_svc.offboard_employee(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/{employee_id}/documents", response_model=EmployeeDocumentOut, status_code=201)
async def upload_document(
    employee_id: uuid.UUID,
    request: Request,
    title: str = Form(...),
    document_category: str = Form(default="certificate"),
    file: UploadFile = File(...),
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:edit")),
    db: Session = Depends(get_db),
):
    content = await file.read()
    return emp_svc.upload_employee_document(
        db,
        auth_ctx=auth_ctx,
        employee_id=employee_id,
        title=title,
        document_category=document_category,
        file_name=file.filename or "document.pdf",
        mime_type=file.content_type or "application/octet-stream",
        content=content,
        request_id=getattr(request.state, "request_id", None),
    )


@router.get("/{employee_id}/documents/{document_id}/download")
def download_document(
    employee_id: uuid.UUID,
    document_id: uuid.UUID,
    auth_ctx: AuthorizationContext = Depends(require_permission("employees.profile:view")),
    db: Session = Depends(get_db),
):
    doc, path = emp_svc.get_employee_document_file(
        db, auth_ctx=auth_ctx, employee_id=employee_id, document_id=document_id
    )
    return FileResponse(path=path, media_type=doc.mime_type, filename=doc.file_name)
