from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .models import Role, TaskStatus, NotificationType


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=128)


class UserOut(ORM):
    id: int
    name: str
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = ""


class MemberOut(ORM):
    role: Role
    user: UserOut


class ProjectOut(ORM):
    id: int
    title: str
    description: str
    created_at: datetime
    members: list[MemberOut] = []


class MemberAdd(BaseModel):
    email: str
    role: Role = Role.MEMBER

    @field_validator("email")
    @classmethod
    def norm(cls, v: str) -> str:
        return v.strip().lower()


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    color: str = Field(default="#6366f1", pattern=r"^#[0-9a-fA-F]{6}$")


class CategoryOut(ORM):
    id: int
    project_id: int
    name: str
    color: str


class MemberRole(BaseModel):
    role: Role


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: TaskStatus = TaskStatus.NEW
    priority: int = Field(default=2, ge=1, le=3)
    due_date: date | None = None
    assignee_id: int | None = None
    category_id: int | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    status: TaskStatus | None = None
    priority: int | None = Field(default=None, ge=1, le=3)
    due_date: date | None = None
    assignee_id: int | None = None
    category_id: int | None = None
    project_id: int | None = None  # перенос задачи в другой проект
    version: int | None = None  # версия, на основе которой правил пользователь


class CommentCreate(BaseModel):
    text: str = Field(min_length=1)


class CommentOut(ORM):
    id: int
    text: str
    created_at: datetime
    author: UserOut


class AttachmentOut(ORM):
    id: int
    file_name: str
    uploaded_at: datetime


class TaskOut(ORM):
    id: int
    project_id: int
    title: str
    description: str
    status: TaskStatus
    priority: int
    due_date: date | None
    category_id: int | None
    assignee_id: int | None
    creator_id: int
    version: int
    created_at: datetime
    is_overdue: bool = False
    comments: list[CommentOut] = []
    attachments: list[AttachmentOut] = []

    @classmethod
    def of(cls, t):
        d = {k: getattr(t, k) for k in cls.model_fields if k != 'is_overdue'}
        return cls(**d, is_overdue=t.is_overdue())


class TaskPage(BaseModel):
    items: list[TaskOut]
    total: int
    page: int
    page_size: int


class NotificationOut(ORM):
    id: int
    task_id: int
    project_id: int = 0
    task_title: str = ""
    type: NotificationType
    is_read: bool
    created_at: datetime

    @classmethod
    def of(cls, n):
        return cls(id=n.id, task_id=n.task_id, project_id=n.task.project_id, task_title=n.task.title,
                   type=n.type, is_read=n.is_read, created_at=n.created_at)


class MemberStats(BaseModel):
    user_id: int
    name: str
    total: int
    done: int
    overdue: int


class Stats(BaseModel):
    total: int
    by_status: dict[str, int]
    overdue: int
    by_member: list[MemberStats]
