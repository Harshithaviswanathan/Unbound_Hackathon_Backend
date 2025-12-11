from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from database import UserRole, RuleAction, CommandStatus

class UserCreate(BaseModel):
    role: UserRole
    credits: int = 100

class UserResponse(BaseModel):
    id: int
    api_key: str
    role: UserRole
    credits: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class UserUpdate(BaseModel):
    credits: Optional[int] = None

class RuleCreate(BaseModel):
    pattern: str
    action: RuleAction

class RuleResponse(BaseModel):
    id: int
    pattern: str
    action: RuleAction
    created_at: datetime
    
    class Config:
        from_attributes = True

class CommandSubmit(BaseModel):
    command_text: str

class CommandResponse(BaseModel):
    id: int
    command_text: str
    status: CommandStatus
    credits_deducted: int
    created_at: datetime
    executed_at: Optional[datetime] = None
    new_balance: Optional[int] = None
    
    class Config:
        from_attributes = True

class AuditLogResponse(BaseModel):
    id: int
    user_id: int
    action: str
    details: str
    created_at: datetime
    
    class Config:
        from_attributes = True

