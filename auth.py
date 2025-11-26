"""
XENODATA SCRAPER - Authentication & Multi-User System
======================================================
JWT authentication, role-based access control, and user management.
"""

import hashlib
import hmac
import json
import logging
import os
import secrets
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from functools import wraps
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
import base64

from config import DATABASES_DIR

logger = logging.getLogger(__name__)

# =============================================================================
# Configuration
# =============================================================================

AUTH_DB_PATH = DATABASES_DIR / "auth.db"
JWT_SECRET = os.environ.get("JWT_SECRET", secrets.token_urlsafe(32))
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24
REFRESH_TOKEN_EXPIRY_DAYS = 30


class Role(Enum):
    """User roles with increasing permissions."""

    VIEWER = "viewer"  # Read-only access
    USER = "user"  # Can run scrapes, view data
    EDITOR = "editor"  # Can modify sources, settings
    ADMIN = "admin"  # Full access including user management
    SUPERADMIN = "superadmin"  # System owner


class Permission(Enum):
    """Granular permissions."""

    # Data access
    VIEW_ARTICLES = "view_articles"
    VIEW_IMAGES = "view_images"
    VIEW_UFO_REPORTS = "view_ufo_reports"
    VIEW_ANALYTICS = "view_analytics"
    VIEW_LOGS = "view_logs"

    # Operations
    RUN_SCRAPE = "run_scrape"
    STOP_SCRAPE = "stop_scrape"
    EXPORT_DATA = "export_data"
    SEARCH = "search"

    # Management
    MANAGE_SOURCES = "manage_sources"
    MANAGE_SETTINGS = "manage_settings"
    MANAGE_USERS = "manage_users"
    MANAGE_ROLES = "manage_roles"

    # System
    VIEW_SYSTEM = "view_system"
    RESTART_SYSTEM = "restart_system"
    BACKUP = "backup"
    RESTORE = "restore"


# Role to permissions mapping
ROLE_PERMISSIONS: Dict[Role, List[Permission]] = {
    Role.VIEWER: [
        Permission.VIEW_ARTICLES,
        Permission.VIEW_IMAGES,
        Permission.VIEW_UFO_REPORTS,
        Permission.SEARCH,
    ],
    Role.USER: [
        Permission.VIEW_ARTICLES,
        Permission.VIEW_IMAGES,
        Permission.VIEW_UFO_REPORTS,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_LOGS,
        Permission.SEARCH,
        Permission.RUN_SCRAPE,
        Permission.EXPORT_DATA,
    ],
    Role.EDITOR: [
        Permission.VIEW_ARTICLES,
        Permission.VIEW_IMAGES,
        Permission.VIEW_UFO_REPORTS,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_LOGS,
        Permission.SEARCH,
        Permission.RUN_SCRAPE,
        Permission.STOP_SCRAPE,
        Permission.EXPORT_DATA,
        Permission.MANAGE_SOURCES,
        Permission.MANAGE_SETTINGS,
    ],
    Role.ADMIN: [
        Permission.VIEW_ARTICLES,
        Permission.VIEW_IMAGES,
        Permission.VIEW_UFO_REPORTS,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_LOGS,
        Permission.SEARCH,
        Permission.RUN_SCRAPE,
        Permission.STOP_SCRAPE,
        Permission.EXPORT_DATA,
        Permission.MANAGE_SOURCES,
        Permission.MANAGE_SETTINGS,
        Permission.MANAGE_USERS,
        Permission.VIEW_SYSTEM,
        Permission.BACKUP,
    ],
    Role.SUPERADMIN: list(Permission),  # All permissions
}


@dataclass
class User:
    """User model."""

    id: str
    username: str
    email: str
    password_hash: str
    role: Role
    is_active: bool = True
    is_verified: bool = False
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    last_login: Optional[str] = None

    # Profile
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None

    # Settings
    preferences: Dict[str, Any] = field(default_factory=dict)
    api_key: Optional[str] = None

    # Security
    failed_login_attempts: int = 0
    locked_until: Optional[str] = None
    mfa_enabled: bool = False
    mfa_secret: Optional[str] = None

    def to_dict(self, include_sensitive: bool = False) -> Dict[str, Any]:
        data = {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "role": self.role.value,
            "is_active": self.is_active,
            "is_verified": self.is_verified,
            "created_at": self.created_at,
            "last_login": self.last_login,
            "display_name": self.display_name,
            "avatar_url": self.avatar_url,
            "preferences": self.preferences,
            "mfa_enabled": self.mfa_enabled,
        }

        if include_sensitive:
            data["api_key"] = self.api_key

        return data

    def has_permission(self, permission: Permission) -> bool:
        """Check if user has a specific permission."""
        return permission in ROLE_PERMISSIONS.get(self.role, [])

    def has_any_permission(self, permissions: List[Permission]) -> bool:
        """Check if user has any of the permissions."""
        user_perms = ROLE_PERMISSIONS.get(self.role, [])
        return any(p in user_perms for p in permissions)


@dataclass
class Session:
    """User session."""

    id: str
    user_id: str
    access_token: str
    refresh_token: str
    created_at: str
    expires_at: str
    refresh_expires_at: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    is_valid: bool = True


# =============================================================================
# Password Hashing
# =============================================================================


class PasswordHasher:
    """Secure password hashing using PBKDF2."""

    ITERATIONS = 100000
    HASH_NAME = "sha256"

    @classmethod
    def hash_password(cls, password: str, salt: Optional[bytes] = None) -> str:
        """Hash a password with salt."""
        if salt is None:
            salt = secrets.token_bytes(32)

        hash_bytes = hashlib.pbkdf2_hmac(
            cls.HASH_NAME, password.encode("utf-8"), salt, cls.ITERATIONS
        )

        # Format: iterations$salt$hash (all base64)
        return f"{cls.ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(hash_bytes).decode()}"

    @classmethod
    def verify_password(cls, password: str, password_hash: str) -> bool:
        """Verify a password against a hash."""
        try:
            parts = password_hash.split("$")
            if len(parts) != 3:
                return False

            iterations = int(parts[0])
            salt = base64.b64decode(parts[1])
            stored_hash = base64.b64decode(parts[2])

            computed_hash = hashlib.pbkdf2_hmac(
                cls.HASH_NAME, password.encode("utf-8"), salt, iterations
            )

            return hmac.compare_digest(computed_hash, stored_hash)
        except Exception:
            return False


# =============================================================================
# JWT Token Handler
# =============================================================================


class JWTHandler:
    """Simple JWT implementation without external dependencies."""

    @staticmethod
    def _base64url_encode(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    @staticmethod
    def _base64url_decode(data: str) -> bytes:
        padding = 4 - len(data) % 4
        data += "=" * padding
        return base64.urlsafe_b64decode(data)

    @classmethod
    def create_token(
        cls,
        payload: Dict[str, Any],
        secret: str = JWT_SECRET,
        expiry_hours: int = JWT_EXPIRY_HOURS,
    ) -> str:
        """Create a JWT token."""
        header = {"alg": "HS256", "typ": "JWT"}

        # Add expiry
        payload = payload.copy()
        payload["exp"] = (datetime.utcnow() + timedelta(hours=expiry_hours)).isoformat()
        payload["iat"] = datetime.utcnow().isoformat()

        # Encode header and payload
        header_b64 = cls._base64url_encode(json.dumps(header).encode())
        payload_b64 = cls._base64url_encode(json.dumps(payload).encode())

        # Create signature
        message = f"{header_b64}.{payload_b64}"
        signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()
        signature_b64 = cls._base64url_encode(signature)

        return f"{header_b64}.{payload_b64}.{signature_b64}"

    @classmethod
    def verify_token(
        cls, token: str, secret: str = JWT_SECRET
    ) -> Optional[Dict[str, Any]]:
        """Verify and decode a JWT token."""
        try:
            parts = token.split(".")
            if len(parts) != 3:
                return None

            header_b64, payload_b64, signature_b64 = parts

            # Verify signature
            message = f"{header_b64}.{payload_b64}"
            expected_signature = hmac.new(
                secret.encode(), message.encode(), hashlib.sha256
            ).digest()

            actual_signature = cls._base64url_decode(signature_b64)

            if not hmac.compare_digest(expected_signature, actual_signature):
                return None

            # Decode payload
            payload = json.loads(cls._base64url_decode(payload_b64))

            # Check expiry
            if "exp" in payload:
                exp = datetime.fromisoformat(payload["exp"])
                if exp < datetime.utcnow():
                    return None

            return payload

        except Exception as e:
            logger.error(f"Token verification failed: {e}")
            return None


# =============================================================================
# Authentication Manager
# =============================================================================


class AuthManager:
    """Manages user authentication and authorization."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or AUTH_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_database(self):
        """Initialize auth database."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                is_active INTEGER DEFAULT 1,
                is_verified INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                last_login TEXT,
                display_name TEXT,
                avatar_url TEXT,
                preferences TEXT DEFAULT '{}',
                api_key TEXT,
                failed_login_attempts INTEGER DEFAULT 0,
                locked_until TEXT,
                mfa_enabled INTEGER DEFAULT 0,
                mfa_secret TEXT
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                access_token TEXT NOT NULL,
                refresh_token TEXT UNIQUE NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                expires_at TEXT NOT NULL,
                refresh_expires_at TEXT NOT NULL,
                ip_address TEXT,
                user_agent TEXT,
                is_valid INTEGER DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                action TEXT NOT NULL,
                resource TEXT,
                details TEXT,
                ip_address TEXT,
                timestamp TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)"
        )
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_refresh ON sessions(refresh_token)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id)"
        )

        conn.commit()
        conn.close()

        # Create default admin if no users exist
        self._create_default_admin()

    def _create_default_admin(self):
        """Create default admin user if no users exist."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            # Create default admin
            admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
            self._create_user_internal(
                cursor,
                username="admin",
                email="admin@localhost",
                password=admin_password,
                role=Role.SUPERADMIN,
                is_verified=True,
            )
            logger.info("Default admin user created (username: admin)")

        conn.commit()
        conn.close()

    def _create_user_internal(
        self,
        cursor,
        username: str,
        email: str,
        password: str,
        role: Role = Role.USER,
        is_verified: bool = False,
    ) -> str:
        """Internal user creation."""
        user_id = secrets.token_urlsafe(16)
        password_hash = PasswordHasher.hash_password(password)
        api_key = secrets.token_urlsafe(32)

        cursor.execute(
            """
            INSERT INTO users (id, username, email, password_hash, role, is_verified, api_key)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
            (
                user_id,
                username,
                email,
                password_hash,
                role.value,
                int(is_verified),
                api_key,
            ),
        )

        return user_id

    def create_user(
        self,
        username: str,
        email: str,
        password: str,
        role: Role = Role.USER,
        is_verified: bool = False,
    ) -> Optional[User]:
        """Create a new user."""
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            user_id = self._create_user_internal(
                cursor, username, email, password, role, is_verified
            )
            conn.commit()

            logger.info(f"User created: {username}")
            return self.get_user_by_id(user_id)

        except sqlite3.IntegrityError as e:
            logger.error(f"User creation failed: {e}")
            return None
        finally:
            conn.close()

    def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return self._row_to_user(row)
        return None

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return self._row_to_user(row)
        return None

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return self._row_to_user(row)
        return None

    def get_user_by_api_key(self, api_key: str) -> Optional[User]:
        """Get user by API key."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE api_key = ?", (api_key,))
        row = cursor.fetchone()
        conn.close()

        if row:
            return self._row_to_user(row)
        return None

    def _row_to_user(self, row) -> User:
        """Convert database row to User object."""
        return User(
            id=row["id"],
            username=row["username"],
            email=row["email"],
            password_hash=row["password_hash"],
            role=Role(row["role"]),
            is_active=bool(row["is_active"]),
            is_verified=bool(row["is_verified"]),
            created_at=row["created_at"],
            last_login=row["last_login"],
            display_name=row["display_name"],
            avatar_url=row["avatar_url"],
            preferences=json.loads(row["preferences"] or "{}"),
            api_key=row["api_key"],
            failed_login_attempts=row["failed_login_attempts"] or 0,
            locked_until=row["locked_until"],
            mfa_enabled=bool(row["mfa_enabled"]),
            mfa_secret=row["mfa_secret"],
        )

    def authenticate(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Optional[Session]:
        """Authenticate user and create session."""
        user = self.get_user_by_username(username)

        if not user:
            user = self.get_user_by_email(username)

        if not user:
            self._log_audit(
                None, "login_failed", "auth", f"Unknown user: {username}", ip_address
            )
            return None

        # Check if account is locked
        if user.locked_until:
            locked = datetime.fromisoformat(user.locked_until)
            if locked > datetime.utcnow():
                self._log_audit(
                    user.id, "login_blocked", "auth", "Account locked", ip_address
                )
                return None

        # Verify password
        if not PasswordHasher.verify_password(password, user.password_hash):
            self._increment_failed_login(user.id)
            self._log_audit(
                user.id, "login_failed", "auth", "Invalid password", ip_address
            )
            return None

        # Check if user is active
        if not user.is_active:
            self._log_audit(
                user.id, "login_blocked", "auth", "Account inactive", ip_address
            )
            return None

        # Create session
        session = self._create_session(user.id, ip_address, user_agent)

        # Update user
        self._update_login_success(user.id)
        self._log_audit(user.id, "login_success", "auth", None, ip_address)

        return session

    def _create_session(
        self,
        user_id: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Session:
        """Create a new session."""
        session_id = secrets.token_urlsafe(32)

        # Create tokens
        access_token = JWTHandler.create_token(
            {"user_id": user_id, "session_id": session_id},
            expiry_hours=JWT_EXPIRY_HOURS,
        )
        refresh_token = secrets.token_urlsafe(64)

        now = datetime.utcnow()
        expires_at = (now + timedelta(hours=JWT_EXPIRY_HOURS)).isoformat()
        refresh_expires_at = (
            now + timedelta(days=REFRESH_TOKEN_EXPIRY_DAYS)
        ).isoformat()

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO sessions 
            (id, user_id, access_token, refresh_token, expires_at, refresh_expires_at, ip_address, user_agent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                session_id,
                user_id,
                access_token,
                refresh_token,
                expires_at,
                refresh_expires_at,
                ip_address,
                user_agent,
            ),
        )

        conn.commit()
        conn.close()

        return Session(
            id=session_id,
            user_id=user_id,
            access_token=access_token,
            refresh_token=refresh_token,
            created_at=now.isoformat(),
            expires_at=expires_at,
            refresh_expires_at=refresh_expires_at,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    def verify_token(self, token: str) -> Optional[User]:
        """Verify access token and return user."""
        payload = JWTHandler.verify_token(token)
        if not payload:
            return None

        user_id = payload.get("user_id")
        if not user_id:
            return None

        return self.get_user_by_id(user_id)

    def refresh_session(self, refresh_token: str) -> Optional[Session]:
        """Refresh session using refresh token."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM sessions 
            WHERE refresh_token = ? AND is_valid = 1
        """,
            (refresh_token,),
        )

        row = cursor.fetchone()

        if not row:
            conn.close()
            return None

        # Check if refresh token expired
        refresh_expires = datetime.fromisoformat(row["refresh_expires_at"])
        if refresh_expires < datetime.utcnow():
            conn.close()
            return None

        # Invalidate old session
        cursor.execute("UPDATE sessions SET is_valid = 0 WHERE id = ?", (row["id"],))
        conn.commit()
        conn.close()

        # Create new session
        return self._create_session(
            row["user_id"], row["ip_address"], row["user_agent"]
        )

    def logout(self, session_id: str):
        """Invalidate a session."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE sessions SET is_valid = 0 WHERE id = ?", (session_id,))

        conn.commit()
        conn.close()

    def logout_all(self, user_id: str):
        """Invalidate all sessions for a user."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE sessions SET is_valid = 0 WHERE user_id = ?", (user_id,))

        conn.commit()
        conn.close()

    def _increment_failed_login(self, user_id: str):
        """Increment failed login counter and possibly lock account."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE users SET failed_login_attempts = failed_login_attempts + 1
            WHERE id = ?
        """,
            (user_id,),
        )

        cursor.execute(
            "SELECT failed_login_attempts FROM users WHERE id = ?", (user_id,)
        )
        attempts = cursor.fetchone()[0]

        # Lock after 5 failed attempts
        if attempts >= 5:
            lock_until = (datetime.utcnow() + timedelta(minutes=15)).isoformat()
            cursor.execute(
                "UPDATE users SET locked_until = ? WHERE id = ?", (lock_until, user_id)
            )

        conn.commit()
        conn.close()

    def _update_login_success(self, user_id: str):
        """Update user on successful login."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE users SET 
                failed_login_attempts = 0,
                locked_until = NULL,
                last_login = ?
            WHERE id = ?
        """,
            (datetime.utcnow().isoformat(), user_id),
        )

        conn.commit()
        conn.close()

    def _log_audit(
        self,
        user_id: Optional[str],
        action: str,
        resource: str,
        details: Optional[str] = None,
        ip_address: Optional[str] = None,
    ):
        """Log an audit event."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO audit_log (user_id, action, resource, details, ip_address)
            VALUES (?, ?, ?, ?, ?)
        """,
            (user_id, action, resource, details, ip_address),
        )

        conn.commit()
        conn.close()

    def get_all_users(self) -> List[User]:
        """Get all users."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()

        return [self._row_to_user(row) for row in rows]

    def update_user_role(self, user_id: str, role: Role) -> bool:
        """Update user role."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("UPDATE users SET role = ? WHERE id = ?", (role.value, user_id))
        updated = cursor.rowcount > 0

        conn.commit()
        conn.close()

        return updated

    def delete_user(self, user_id: str) -> bool:
        """Delete a user."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Delete sessions first
        cursor.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        deleted = cursor.rowcount > 0

        conn.commit()
        conn.close()

        return deleted


# =============================================================================
# Flask Integration
# =============================================================================


def create_flask_auth_routes(app, auth_manager: AuthManager):
    """Create Flask authentication routes."""
    from flask import request, jsonify, g

    @app.before_request
    def load_user():
        """Load user from token before each request."""
        g.user = None

        # Check for bearer token
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            g.user = auth_manager.verify_token(token)

        # Check for API key
        if not g.user:
            api_key = request.headers.get("X-API-Key")
            if api_key:
                g.user = auth_manager.get_user_by_api_key(api_key)

    @app.route("/api/v1/auth/login", methods=["POST"])
    def login():
        data = request.get_json() or {}
        username = data.get("username")
        password = data.get("password")

        if not username or not password:
            return jsonify({"error": "Username and password required"}), 400

        session = auth_manager.authenticate(
            username, password, request.remote_addr, request.user_agent.string
        )

        if not session:
            return jsonify({"error": "Invalid credentials"}), 401

        return jsonify(
            {
                "access_token": session.access_token,
                "refresh_token": session.refresh_token,
                "expires_at": session.expires_at,
                "token_type": "bearer",
            }
        )

    @app.route("/api/v1/auth/refresh", methods=["POST"])
    def refresh():
        data = request.get_json() or {}
        refresh_token = data.get("refresh_token")

        if not refresh_token:
            return jsonify({"error": "Refresh token required"}), 400

        session = auth_manager.refresh_session(refresh_token)

        if not session:
            return jsonify({"error": "Invalid refresh token"}), 401

        return jsonify(
            {
                "access_token": session.access_token,
                "refresh_token": session.refresh_token,
                "expires_at": session.expires_at,
                "token_type": "bearer",
            }
        )

    @app.route("/api/v1/auth/logout", methods=["POST"])
    def logout():
        if g.user:
            # Get session from token
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
                payload = JWTHandler.verify_token(token)
                if payload and "session_id" in payload:
                    auth_manager.logout(payload["session_id"])

        return jsonify({"status": "logged_out"})

    @app.route("/api/v1/auth/me")
    def me():
        if not g.user:
            return jsonify({"error": "Not authenticated"}), 401

        return jsonify(g.user.to_dict())

    @app.route("/api/v1/auth/register", methods=["POST"])
    def register():
        data = request.get_json() or {}

        username = data.get("username")
        email = data.get("email")
        password = data.get("password")

        if not all([username, email, password]):
            return jsonify({"error": "All fields required"}), 400

        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters"}), 400

        user = auth_manager.create_user(username, email, password)

        if not user:
            return jsonify({"error": "Username or email already exists"}), 400

        return jsonify({"status": "registered", "user_id": user.id})


def require_auth(f):
    """Decorator to require authentication."""

    @wraps(f)
    def decorated(*args, **kwargs):
        from flask import g, jsonify

        if not g.get("user"):
            return jsonify({"error": "Authentication required"}), 401

        return f(*args, **kwargs)

    return decorated


def require_permission(permission: Permission):
    """Decorator to require specific permission."""

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            from flask import g, jsonify

            if not g.get("user"):
                return jsonify({"error": "Authentication required"}), 401

            if not g.user.has_permission(permission):
                return jsonify({"error": "Permission denied"}), 403

            return f(*args, **kwargs)

        return decorated

    return decorator


def require_role(role: Role):
    """Decorator to require specific role or higher."""

    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            from flask import g, jsonify

            if not g.get("user"):
                return jsonify({"error": "Authentication required"}), 401

            role_order = [
                Role.VIEWER,
                Role.USER,
                Role.EDITOR,
                Role.ADMIN,
                Role.SUPERADMIN,
            ]
            user_idx = (
                role_order.index(g.user.role) if g.user.role in role_order else -1
            )
            required_idx = role_order.index(role)

            if user_idx < required_idx:
                return jsonify({"error": "Insufficient role"}), 403

            return f(*args, **kwargs)

        return decorated

    return decorator


# =============================================================================
# Convenience Functions
# =============================================================================

_auth_manager: Optional[AuthManager] = None


def get_auth_manager() -> AuthManager:
    """Get singleton auth manager."""
    global _auth_manager
    if _auth_manager is None:
        _auth_manager = AuthManager()
    return _auth_manager
