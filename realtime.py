"""
XENODATA SCRAPER - Real-Time Monitoring System
===============================================
WebSocket-based real-time updates for scraping progress, stats, and alerts.
"""

import asyncio
import json
import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Dict, List, Any, Callable, Set
from queue import Queue
import hashlib

logger = logging.getLogger(__name__)


# =============================================================================
# Event Types
# =============================================================================


class EventType(Enum):
    """Types of real-time events."""

    # Scraping events
    SCRAPE_STARTED = "scrape_started"
    SCRAPE_PROGRESS = "scrape_progress"
    SCRAPE_COMPLETED = "scrape_completed"
    SCRAPE_FAILED = "scrape_failed"
    SCRAPE_CANCELLED = "scrape_cancelled"

    # Article events
    ARTICLE_FOUND = "article_found"
    ARTICLE_SAVED = "article_saved"
    ARTICLE_DUPLICATE = "article_duplicate"

    # Image events
    IMAGE_DOWNLOADED = "image_downloaded"
    IMAGE_FAILED = "image_failed"

    # System events
    SOURCE_STATUS = "source_status"
    RATE_LIMIT_HIT = "rate_limit_hit"
    CIRCUIT_BREAKER = "circuit_breaker"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

    # Stats updates
    STATS_UPDATE = "stats_update"
    LIVE_STATS = "live_stats"

    # Connection events
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    HEARTBEAT = "heartbeat"


class Priority(Enum):
    """Event priority levels."""

    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class RealtimeEvent:
    """A real-time event."""

    type: EventType
    data: Dict[str, Any]
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    priority: Priority = Priority.NORMAL
    source: Optional[str] = None
    session_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "priority": self.priority.value,
            "source": self.source,
            "session_id": self.session_id,
        }


@dataclass
class ScrapeSession:
    """Tracks a scraping session."""

    id: str
    started_at: str
    status: str = "running"
    sources: List[str] = field(default_factory=list)
    total_sources: int = 0
    completed_sources: int = 0
    total_articles: int = 0
    new_articles: int = 0
    total_images: int = 0
    errors: List[Dict[str, Any]] = field(default_factory=list)
    current_source: Optional[str] = None
    current_url: Optional[str] = None
    progress_pct: float = 0.0
    eta_seconds: Optional[int] = None
    ended_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LiveStats:
    """Live statistics for dashboard."""

    total_articles: int = 0
    articles_today: int = 0
    total_images: int = 0
    active_sources: int = 0
    error_count: int = 0
    last_scrape: Optional[str] = None
    scrape_rate: float = 0.0  # articles per hour
    uptime_seconds: int = 0
    memory_mb: float = 0.0
    active_sessions: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# =============================================================================
# Event Manager
# =============================================================================


class EventManager:
    """Manages real-time events and subscriptions."""

    def __init__(self, max_history: int = 1000):
        self.max_history = max_history
        self.event_history: List[RealtimeEvent] = []
        self.subscribers: Dict[str, Set[Callable]] = defaultdict(set)
        self.sessions: Dict[str, ScrapeSession] = {}
        self.live_stats = LiveStats()
        self._lock = threading.Lock()
        self._event_queue: Queue = Queue()
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None

        # Rate tracking
        self._article_timestamps: List[float] = []
        self._start_time = time.time()

    def start(self):
        """Start the event processing worker."""
        if self._running:
            return

        self._running = True
        self._worker_thread = threading.Thread(target=self._process_events, daemon=True)
        self._worker_thread.start()
        logger.info("Event manager started")

    def stop(self):
        """Stop the event processing worker."""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=5)
        logger.info("Event manager stopped")

    def _process_events(self):
        """Process events from queue."""
        while self._running:
            try:
                if not self._event_queue.empty():
                    event = self._event_queue.get(timeout=0.1)
                    self._dispatch_event(event)
                else:
                    time.sleep(0.05)
            except Exception as e:
                logger.error(f"Event processing error: {e}")

    def _dispatch_event(self, event: RealtimeEvent):
        """Dispatch event to all subscribers."""
        with self._lock:
            # Add to history
            self.event_history.append(event)
            if len(self.event_history) > self.max_history:
                self.event_history = self.event_history[-self.max_history :]

            # Notify subscribers
            event_type = event.type.value

            # Notify type-specific subscribers
            for callback in self.subscribers.get(event_type, set()):
                try:
                    callback(event)
                except Exception as e:
                    logger.error(f"Subscriber callback error: {e}")

            # Notify "all" subscribers
            for callback in self.subscribers.get("*", set()):
                try:
                    callback(event)
                except Exception as e:
                    logger.error(f"Subscriber callback error: {e}")

    def emit(self, event: RealtimeEvent):
        """Emit an event."""
        self._event_queue.put(event)

    def emit_simple(
        self,
        event_type: EventType,
        data: Dict[str, Any],
        source: Optional[str] = None,
        session_id: Optional[str] = None,
        priority: Priority = Priority.NORMAL,
    ):
        """Emit an event with simple parameters."""
        event = RealtimeEvent(
            type=event_type,
            data=data,
            source=source,
            session_id=session_id,
            priority=priority,
        )
        self.emit(event)

    def subscribe(self, event_type: str, callback: Callable):
        """Subscribe to events of a specific type. Use '*' for all events."""
        with self._lock:
            self.subscribers[event_type].add(callback)

    def unsubscribe(self, event_type: str, callback: Callable):
        """Unsubscribe from events."""
        with self._lock:
            self.subscribers[event_type].discard(callback)

    def get_history(
        self,
        event_type: Optional[str] = None,
        limit: int = 100,
        since: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get event history."""
        with self._lock:
            events = self.event_history.copy()

        if event_type:
            events = [e for e in events if e.type.value == event_type]

        if since:
            events = [e for e in events if e.timestamp > since]

        return [e.to_dict() for e in events[-limit:]]

    # =========================================================================
    # Session Management
    # =========================================================================

    def create_session(self, sources: List[str]) -> ScrapeSession:
        """Create a new scraping session."""
        session_id = hashlib.md5(f"{time.time()}{sources}".encode()).hexdigest()[:12]

        session = ScrapeSession(
            id=session_id,
            started_at=datetime.utcnow().isoformat(),
            sources=sources,
            total_sources=len(sources),
        )

        with self._lock:
            self.sessions[session_id] = session
            self.live_stats.active_sessions += 1

        self.emit_simple(
            EventType.SCRAPE_STARTED,
            {"session_id": session_id, "sources": sources, "total": len(sources)},
            session_id=session_id,
            priority=Priority.HIGH,
        )

        return session

    def update_session(self, session_id: str, **kwargs) -> Optional[ScrapeSession]:
        """Update session state."""
        with self._lock:
            session = self.sessions.get(session_id)
            if not session:
                return None

            for key, value in kwargs.items():
                if hasattr(session, key):
                    setattr(session, key, value)

            # Calculate progress
            if session.total_sources > 0:
                session.progress_pct = (
                    session.completed_sources / session.total_sources * 100
                )

        # Emit progress event
        self.emit_simple(
            EventType.SCRAPE_PROGRESS, session.to_dict(), session_id=session_id
        )

        return session

    def end_session(
        self, session_id: str, status: str = "completed"
    ) -> Optional[ScrapeSession]:
        """End a scraping session."""
        with self._lock:
            session = self.sessions.get(session_id)
            if not session:
                return None

            session.status = status
            session.ended_at = datetime.utcnow().isoformat()
            session.progress_pct = 100.0

            self.live_stats.active_sessions = max(
                0, self.live_stats.active_sessions - 1
            )
            self.live_stats.last_scrape = session.ended_at

        event_type = (
            EventType.SCRAPE_COMPLETED
            if status == "completed"
            else EventType.SCRAPE_FAILED
        )

        self.emit_simple(
            event_type, session.to_dict(), session_id=session_id, priority=Priority.HIGH
        )

        return session

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session info."""
        with self._lock:
            session = self.sessions.get(session_id)
            return session.to_dict() if session else None

    def get_active_sessions(self) -> List[Dict[str, Any]]:
        """Get all active sessions."""
        with self._lock:
            return [
                s.to_dict() for s in self.sessions.values() if s.status == "running"
            ]

    # =========================================================================
    # Stats Tracking
    # =========================================================================

    def record_article(self, session_id: Optional[str] = None, is_new: bool = True):
        """Record an article being found/saved."""
        with self._lock:
            self.live_stats.total_articles += 1
            if is_new:
                self.live_stats.articles_today += 1

            # Track rate
            self._article_timestamps.append(time.time())
            # Keep only last hour
            cutoff = time.time() - 3600
            self._article_timestamps = [
                t for t in self._article_timestamps if t > cutoff
            ]
            self.live_stats.scrape_rate = len(self._article_timestamps)

            if session_id and session_id in self.sessions:
                self.sessions[session_id].total_articles += 1
                if is_new:
                    self.sessions[session_id].new_articles += 1

    def record_image(self, session_id: Optional[str] = None):
        """Record an image being downloaded."""
        with self._lock:
            self.live_stats.total_images += 1
            if session_id and session_id in self.sessions:
                self.sessions[session_id].total_images += 1

    def record_error(self, session_id: Optional[str] = None, error: str = ""):
        """Record an error."""
        with self._lock:
            self.live_stats.error_count += 1
            if session_id and session_id in self.sessions:
                self.sessions[session_id].errors.append(
                    {"error": error, "timestamp": datetime.utcnow().isoformat()}
                )

    def get_live_stats(self) -> Dict[str, Any]:
        """Get current live stats."""
        with self._lock:
            self.live_stats.uptime_seconds = int(time.time() - self._start_time)

            # Get memory usage
            try:
                import psutil

                process = psutil.Process()
                self.live_stats.memory_mb = process.memory_info().rss / 1024 / 1024
            except ImportError:
                pass

            return self.live_stats.to_dict()

    def emit_stats_update(self):
        """Emit current stats as an event."""
        self.emit_simple(
            EventType.LIVE_STATS, self.get_live_stats(), priority=Priority.LOW
        )


# =============================================================================
# Flask-SocketIO Integration
# =============================================================================


class RealtimeWebSocket:
    """WebSocket handler for Flask-SocketIO."""

    def __init__(self, socketio, event_manager: EventManager):
        self.socketio = socketio
        self.event_manager = event_manager
        self.connected_clients: Set[str] = set()
        self._stats_task = None

        # Register event handlers
        self._setup_socketio_handlers()

        # Subscribe to all events
        event_manager.subscribe("*", self._on_event)

    def _setup_socketio_handlers(self):
        """Setup SocketIO event handlers."""

        @self.socketio.on("connect")
        def handle_connect():
            from flask import request

            client_id = request.sid
            self.connected_clients.add(client_id)

            # Send initial state
            self.socketio.emit(
                "connected",
                {
                    "status": "ok",
                    "client_id": client_id,
                    "timestamp": datetime.utcnow().isoformat(),
                },
                room=client_id,
            )

            # Send current stats
            self.socketio.emit(
                "live_stats", self.event_manager.get_live_stats(), room=client_id
            )

            # Send active sessions
            self.socketio.emit(
                "active_sessions",
                self.event_manager.get_active_sessions(),
                room=client_id,
            )

            logger.info(f"Client connected: {client_id}")

        @self.socketio.on("disconnect")
        def handle_disconnect():
            from flask import request

            client_id = request.sid
            self.connected_clients.discard(client_id)
            logger.info(f"Client disconnected: {client_id}")

        @self.socketio.on("subscribe")
        def handle_subscribe(data):
            """Subscribe client to specific event types."""
            from flask import request

            client_id = request.sid
            event_types = data.get("events", [])

            # Join rooms for each event type
            for event_type in event_types:
                self.socketio.server.enter_room(client_id, event_type)

            self.socketio.emit("subscribed", {"events": event_types}, room=client_id)

        @self.socketio.on("get_stats")
        def handle_get_stats():
            from flask import request

            self.socketio.emit(
                "live_stats", self.event_manager.get_live_stats(), room=request.sid
            )

        @self.socketio.on("get_sessions")
        def handle_get_sessions():
            from flask import request

            self.socketio.emit(
                "active_sessions",
                self.event_manager.get_active_sessions(),
                room=request.sid,
            )

        @self.socketio.on("get_history")
        def handle_get_history(data):
            from flask import request

            event_type = data.get("type")
            limit = data.get("limit", 100)
            since = data.get("since")

            history = self.event_manager.get_history(
                event_type=event_type, limit=limit, since=since
            )

            self.socketio.emit("event_history", {"events": history}, room=request.sid)

        @self.socketio.on("ping")
        def handle_ping():
            from flask import request

            self.socketio.emit(
                "pong", {"timestamp": datetime.utcnow().isoformat()}, room=request.sid
            )

    def _on_event(self, event: RealtimeEvent):
        """Handle event from event manager."""
        event_data = event.to_dict()

        # Broadcast to all clients
        self.socketio.emit(event.type.value, event_data)

        # Also emit to event-type specific room
        self.socketio.emit("event", event_data, room=event.type.value)

    def start_stats_broadcast(self, interval: float = 5.0):
        """Start periodic stats broadcast."""

        def broadcast_stats():
            while True:
                try:
                    self.event_manager.emit_stats_update()
                    time.sleep(interval)
                except Exception as e:
                    logger.error(f"Stats broadcast error: {e}")
                    time.sleep(interval)

        self._stats_task = threading.Thread(target=broadcast_stats, daemon=True)
        self._stats_task.start()

    def broadcast(self, event_type: str, data: Dict[str, Any]):
        """Broadcast a message to all connected clients."""
        self.socketio.emit(event_type, data)


# =============================================================================
# Progress Tracker
# =============================================================================


class ProgressTracker:
    """Tracks progress of long-running operations."""

    def __init__(self, event_manager: EventManager):
        self.event_manager = event_manager
        self.operations: Dict[str, Dict[str, Any]] = {}

    def start_operation(
        self,
        operation_id: str,
        name: str,
        total: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Start tracking an operation."""
        self.operations[operation_id] = {
            "id": operation_id,
            "name": name,
            "total": total,
            "current": 0,
            "percentage": 0,
            "status": "running",
            "started_at": datetime.utcnow().isoformat(),
            "metadata": metadata or {},
            "messages": [],
        }

        self.event_manager.emit_simple(
            EventType.INFO,
            {"operation": self.operations[operation_id], "action": "started"},
            priority=Priority.NORMAL,
        )

        return operation_id

    def update(self, operation_id: str, current: int, message: Optional[str] = None):
        """Update operation progress."""
        if operation_id not in self.operations:
            return

        op = self.operations[operation_id]
        op["current"] = current
        op["percentage"] = int(current / op["total"] * 100) if op["total"] > 0 else 0

        if message:
            op["messages"].append(
                {"text": message, "timestamp": datetime.utcnow().isoformat()}
            )

        self.event_manager.emit_simple(
            EventType.SCRAPE_PROGRESS, {"operation": op}, priority=Priority.LOW
        )

    def complete(self, operation_id: str, message: Optional[str] = None):
        """Mark operation as complete."""
        if operation_id not in self.operations:
            return

        op = self.operations[operation_id]
        op["status"] = "completed"
        op["percentage"] = 100
        op["completed_at"] = datetime.utcnow().isoformat()

        if message:
            op["messages"].append(
                {"text": message, "timestamp": datetime.utcnow().isoformat()}
            )

        self.event_manager.emit_simple(
            EventType.SCRAPE_COMPLETED, {"operation": op}, priority=Priority.HIGH
        )

    def fail(self, operation_id: str, error: str):
        """Mark operation as failed."""
        if operation_id not in self.operations:
            return

        op = self.operations[operation_id]
        op["status"] = "failed"
        op["error"] = error
        op["failed_at"] = datetime.utcnow().isoformat()

        self.event_manager.emit_simple(
            EventType.SCRAPE_FAILED,
            {"operation": op, "error": error},
            priority=Priority.CRITICAL,
        )

    def get_operation(self, operation_id: str) -> Optional[Dict[str, Any]]:
        """Get operation status."""
        return self.operations.get(operation_id)


# =============================================================================
# Global Instance
# =============================================================================

_event_manager: Optional[EventManager] = None
_progress_tracker: Optional[ProgressTracker] = None


def get_event_manager() -> EventManager:
    """Get singleton event manager."""
    global _event_manager
    if _event_manager is None:
        _event_manager = EventManager()
        _event_manager.start()
    return _event_manager


def get_progress_tracker() -> ProgressTracker:
    """Get singleton progress tracker."""
    global _progress_tracker
    if _progress_tracker is None:
        _progress_tracker = ProgressTracker(get_event_manager())
    return _progress_tracker


def emit_event(event_type: EventType, data: Dict[str, Any], **kwargs):
    """Convenience function to emit an event."""
    get_event_manager().emit_simple(event_type, data, **kwargs)


def setup_realtime_websocket(socketio) -> RealtimeWebSocket:
    """Setup realtime websocket with Flask-SocketIO."""
    event_manager = get_event_manager()
    ws = RealtimeWebSocket(socketio, event_manager)
    ws.start_stats_broadcast()
    return ws
