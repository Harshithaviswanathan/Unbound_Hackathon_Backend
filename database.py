from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import enum

Base = declarative_base()

class UserRole(enum.Enum):
    ADMIN = "admin"
    MEMBER = "member"

class RuleAction(enum.Enum):
    AUTO_ACCEPT = "AUTO_ACCEPT"
    AUTO_REJECT = "AUTO_REJECT"

class CommandStatus(enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    EXECUTED = "executed"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    api_key = Column(String, unique=True, index=True, nullable=False)
    role = Column(SQLEnum(UserRole), nullable=False)
    credits = Column(Integer, default=100, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    commands = relationship("Command", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")

class Rule(Base):
    __tablename__ = "rules"
    
    id = Column(Integer, primary_key=True, index=True)
    pattern = Column(String, nullable=False)
    action = Column(SQLEnum(RuleAction), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Command(Base):
    __tablename__ = "commands"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    command_text = Column(Text, nullable=False)
    status = Column(SQLEnum(CommandStatus), default=CommandStatus.PENDING)
    credits_deducted = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    executed_at = Column(DateTime, nullable=True)
    
    user = relationship("User", back_populates="commands")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String, nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="audit_logs")

# Database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./command_gateway.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Seed default admin user
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == UserRole.ADMIN).first()
        if not admin:
            admin = User(
                api_key="admin_key_12345",
                role=UserRole.ADMIN,
                credits=1000
            )
            db.add(admin)
            db.commit()
            print(f"Created default admin user with API key: {admin.api_key}")
        
        # Seed default rules
        rules_count = db.query(Rule).count()
        if rules_count == 0:
            default_rules = [
                Rule(pattern=":(){ :|:& };:", action=RuleAction.AUTO_REJECT),
                Rule(pattern="rm\\s+-rf\\s+/", action=RuleAction.AUTO_REJECT),
                Rule(pattern="mkfs\\.", action=RuleAction.AUTO_REJECT),
                Rule(pattern="git\\s+(status|log|diff)", action=RuleAction.AUTO_ACCEPT),
                Rule(pattern="^(ls|cat|pwd|echo)", action=RuleAction.AUTO_ACCEPT),
            ]
            db.add_all(default_rules)
            db.commit()
            print("Seeded default rules")
    finally:
        db.close()

