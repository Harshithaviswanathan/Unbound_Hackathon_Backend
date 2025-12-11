# Command Gateway - Backend

FastAPI backend for the Command Gateway system.

## Setup

### 1. Install Dependencies

```bash
cd Backend
pip install -r requirements.txt
```

### 2. Run the Server

```bash
uvicorn main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`

API documentation (Swagger UI) will be available at `http://localhost:8000/docs`

## Default Admin User

On first run, the system creates a default admin user:
- **API Key**: `admin_key_12345`
- **Credits**: 1000
- **Role**: admin

## API Endpoints

### Authentication
All endpoints require an `X-API-Key` header with the user's API key.

### User Endpoints
- `GET /users/me` - Get current user info
- `GET /users` - Get all users (admin only)
- `POST /users` - Create new user (admin only)
- `PUT /users/{user_id}/credits` - Update user credits (admin only)

### Rule Endpoints
- `GET /rules` - Get all rules (admin only)
- `POST /rules` - Create new rule (admin only)
- `DELETE /rules/{rule_id}` - Delete rule (admin only)

### Command Endpoints
- `POST /commands` - Submit a command
- `GET /commands` - Get user's command history

### Audit Log Endpoints
- `GET /audit-logs` - Get audit logs (admin only)

## Database

Uses SQLite database (`command_gateway.db`) created automatically on first run.

