from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import SessionLocal, init_db, User, Rule, Command, AuditLog, UserRole, RuleAction, CommandStatus
from models import (
    UserCreate, UserResponse, UserUpdate,
    RuleCreate, RuleResponse,
    CommandSubmit, CommandResponse,
    AuditLogResponse
)
import re
import secrets
from datetime import datetime
from typing import List, Optional

app = FastAPI(title="Command Gateway API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database
init_db()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Dependency to get current user from API key
def get_current_user(api_key: str = Header(..., alias="X-API-Key"), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.api_key == api_key).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return user

# Dependency to check admin role
def get_admin_user(current_user: User = Depends(get_current_user)):
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

# ============ USER ENDPOINTS ============

@app.get("/users/me", response_model=UserResponse)
def get_current_user_info(current_user: User = Depends(get_current_user)):
    return current_user

@app.get("/users", response_model=List[UserResponse])
def get_all_users(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.query(User).all()
    return users

@app.post("/users", response_model=UserResponse)
def create_user(user_data: UserCreate, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    # Generate API key
    api_key = f"user_key_{secrets.token_urlsafe(16)}"
    
    new_user = User(
        api_key=api_key,
        role=user_data.role,
        credits=user_data.credits
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Log action
    audit_log = AuditLog(
        user_id=admin.id,
        action="USER_CREATED",
        details=f"Created user {new_user.id} with role {new_user.role.value}"
    )
    db.add(audit_log)
    db.commit()
    
    return new_user

@app.put("/users/{user_id}/credits")
def update_user_credits(
    user_id: int,
    credits_data: UserUpdate,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if credits_data.credits is not None:
        user.credits = credits_data.credits
        db.commit()
        db.refresh(user)
        
        # Log action
        audit_log = AuditLog(
            user_id=admin.id,
            action="CREDITS_UPDATED",
            details=f"Updated credits for user {user_id} to {credits_data.credits}"
        )
        db.add(audit_log)
        db.commit()
    
    return {"message": "Credits updated", "user": user}

# ============ RULE ENDPOINTS ============

@app.get("/rules", response_model=List[RuleResponse])
def get_rules(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    rules = db.query(Rule).order_by(Rule.id).all()
    return rules

@app.post("/rules", response_model=RuleResponse)
def create_rule(rule_data: RuleCreate, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    # Validate regex pattern
    try:
        re.compile(rule_data.pattern)
    except re.error as e:
        raise HTTPException(status_code=400, detail=f"Invalid regex pattern: {str(e)}")
    
    new_rule = Rule(
        pattern=rule_data.pattern,
        action=rule_data.action
    )
    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)
    
    # Log action
    audit_log = AuditLog(
        user_id=admin.id,
        action="RULE_CREATED",
        details=f"Created rule: {rule_data.pattern} -> {rule_data.action.value}"
    )
    db.add(audit_log)
    db.commit()
    
    return new_rule

@app.delete("/rules/{rule_id}")
def delete_rule(rule_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    rule = db.query(Rule).filter(Rule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Rule not found")
    
    db.delete(rule)
    db.commit()
    
    # Log action
    audit_log = AuditLog(
        user_id=admin.id,
        action="RULE_DELETED",
        details=f"Deleted rule {rule_id}: {rule.pattern}"
    )
    db.add(audit_log)
    db.commit()
    
    return {"message": "Rule deleted"}

# ============ COMMAND ENDPOINTS ============

def match_rule(command_text: str, db: Session) -> Optional[Rule]:
    """Match command against rules, first match wins"""
    rules = db.query(Rule).order_by(Rule.id).all()
    for rule in rules:
        try:
            if re.search(rule.pattern, command_text):
                return rule
        except re.error:
            continue  # Skip invalid regex
    return None

@app.post("/commands", response_model=CommandResponse)
def submit_command(
    command_data: CommandSubmit,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check credits
    if current_user.credits <= 0:
        command = Command(
            user_id=current_user.id,
            command_text=command_data.command_text,
            status=CommandStatus.REJECTED,
            credits_deducted=0
        )
        db.add(command)
        
        audit_log = AuditLog(
            user_id=current_user.id,
            action="COMMAND_REJECTED",
            details=f"Command rejected: Insufficient credits - {command_data.command_text}"
        )
        db.add(audit_log)
        db.commit()
        db.refresh(command)
        
        return CommandResponse(
            id=command.id,
            command_text=command.command_text,
            status=command.status,
            credits_deducted=0,
            created_at=command.created_at,
            executed_at=None,
            new_balance=current_user.credits
        )
    
    # Match against rules
    matched_rule = match_rule(command_data.command_text, db)
    
    if matched_rule:
        if matched_rule.action == RuleAction.AUTO_ACCEPT:
            # Execute command (mocked)
            current_user.credits -= 1
            command = Command(
                user_id=current_user.id,
                command_text=command_data.command_text,
                status=CommandStatus.EXECUTED,
                credits_deducted=1,
                executed_at=datetime.utcnow()
            )
            db.add(command)
            
            audit_log = AuditLog(
                user_id=current_user.id,
                action="COMMAND_EXECUTED",
                details=f"Command executed: {command_data.command_text}"
            )
            db.add(audit_log)
            db.commit()
            db.refresh(command)
            db.refresh(current_user)
            
            return CommandResponse(
                id=command.id,
                command_text=command.command_text,
                status=command.status,
                credits_deducted=1,
                created_at=command.created_at,
                executed_at=command.executed_at,
                new_balance=current_user.credits
            )
        else:  # AUTO_REJECT
            command = Command(
                user_id=current_user.id,
                command_text=command_data.command_text,
                status=CommandStatus.REJECTED,
                credits_deducted=0
            )
            db.add(command)
            
            audit_log = AuditLog(
                user_id=current_user.id,
                action="COMMAND_REJECTED",
                details=f"Command rejected by rule: {command_data.command_text}"
            )
            db.add(audit_log)
            db.commit()
            db.refresh(command)
            
            return CommandResponse(
                id=command.id,
                command_text=command.command_text,
                status=command.status,
                credits_deducted=0,
                created_at=command.created_at,
                executed_at=None,
                new_balance=current_user.credits
            )
    else:
        # No rule matched - default to reject
        command = Command(
            user_id=current_user.id,
            command_text=command_data.command_text,
            status=CommandStatus.REJECTED,
            credits_deducted=0
        )
        db.add(command)
        
        audit_log = AuditLog(
            user_id=current_user.id,
            action="COMMAND_REJECTED",
            details=f"Command rejected: No matching rule - {command_data.command_text}"
        )
        db.add(audit_log)
        db.commit()
        db.refresh(command)
        
        return CommandResponse(
            id=command.id,
            command_text=command.command_text,
            status=command.status,
            credits_deducted=0,
            created_at=command.created_at,
            executed_at=None,
            new_balance=current_user.credits
        )

@app.get("/commands", response_model=List[CommandResponse])
def get_commands(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    commands = db.query(Command).filter(Command.user_id == current_user.id).order_by(Command.created_at.desc()).all()
    return commands

# ============ AUDIT LOG ENDPOINTS ============

@app.get("/audit-logs", response_model=List[AuditLogResponse])
def get_audit_logs(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
    return logs

@app.get("/")
def root():
    return {"message": "Command Gateway API", "status": "running"}

