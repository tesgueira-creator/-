"""
XENODATA SCRAPER - API Documentation System
============================================
Interactive Swagger/OpenAPI documentation.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)


# =============================================================================
# OpenAPI Schema Models
# =============================================================================


class ParameterLocation(Enum):
    QUERY = "query"
    PATH = "path"
    HEADER = "header"
    COOKIE = "cookie"


class ParameterType(Enum):
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    ARRAY = "array"
    OBJECT = "object"


@dataclass
class APIParameter:
    """API parameter definition."""

    name: str
    location: ParameterLocation
    param_type: ParameterType
    description: str = ""
    required: bool = False
    default: Any = None
    example: Any = None
    enum: List[Any] = field(default_factory=list)


@dataclass
class APIResponse:
    """API response definition."""

    status_code: int
    description: str
    content_type: str = "application/json"
    schema: Dict[str, Any] = field(default_factory=dict)
    example: Any = None


@dataclass
class APIEndpoint:
    """API endpoint definition."""

    path: str
    method: str  # GET, POST, PUT, DELETE, PATCH
    summary: str
    description: str = ""
    tags: List[str] = field(default_factory=list)
    parameters: List[APIParameter] = field(default_factory=list)
    request_body: Optional[Dict[str, Any]] = None
    responses: List[APIResponse] = field(default_factory=list)
    security: List[str] = field(default_factory=list)
    deprecated: bool = False


# =============================================================================
# API Documentation Registry
# =============================================================================


class APIDocumentation:
    """
    API Documentation generator for OpenAPI 3.0 spec.
    """

    def __init__(
        self,
        title: str = "XENODATA Scraper API",
        version: str = "2.0.0",
        description: str = None,
    ):
        self.title = title
        self.version = version
        self.description = description or self._default_description()

        self.endpoints: List[APIEndpoint] = []
        self.tags: Dict[str, str] = {}  # tag -> description
        self.schemas: Dict[str, Dict[str, Any]] = {}

        # Register built-in endpoints
        self._register_builtin_endpoints()

    def _default_description(self) -> str:
        return """
# XENODATA Scraper API

A powerful API for paranormal and UFO data aggregation.

## Features

- **Scraping**: Run and manage web scraping tasks
- **Search**: Full-text search with filters
- **Analytics**: Data trends and statistics
- **Notifications**: Webhook and email alerts
- **Real-time**: WebSocket for live updates

## Authentication

Most endpoints require authentication. Use one of:
- **Bearer Token**: `Authorization: Bearer <token>`
- **API Key**: `X-API-Key: <key>`

## Rate Limiting

- 100 requests per minute for authenticated users
- 20 requests per minute for unauthenticated users
        """

    def add_tag(self, name: str, description: str):
        """Add an API tag."""
        self.tags[name] = description

    def add_schema(self, name: str, schema: Dict[str, Any]):
        """Add a reusable schema."""
        self.schemas[name] = schema

    def add_endpoint(self, endpoint: APIEndpoint):
        """Add an API endpoint."""
        self.endpoints.append(endpoint)

    def generate_openapi(self) -> Dict[str, Any]:
        """Generate OpenAPI 3.0 specification."""
        spec = {
            "openapi": "3.0.3",
            "info": {
                "title": self.title,
                "version": self.version,
                "description": self.description,
                "contact": {
                    "name": "XENODATA Support",
                    "email": "support@xenodata.local",
                },
                "license": {
                    "name": "MIT",
                    "url": "https://opensource.org/licenses/MIT",
                },
            },
            "servers": [
                {
                    "url": "http://localhost:5000",
                    "description": "Local development server",
                }
            ],
            "tags": [
                {"name": tag, "description": desc} for tag, desc in self.tags.items()
            ],
            "paths": self._generate_paths(),
            "components": {
                "schemas": self._generate_schemas(),
                "securitySchemes": {
                    "BearerAuth": {
                        "type": "http",
                        "scheme": "bearer",
                        "bearerFormat": "JWT",
                    },
                    "ApiKeyAuth": {
                        "type": "apiKey",
                        "in": "header",
                        "name": "X-API-Key",
                    },
                },
            },
        }

        return spec

    def _generate_paths(self) -> Dict[str, Any]:
        """Generate paths section."""
        paths = {}

        for endpoint in self.endpoints:
            if endpoint.path not in paths:
                paths[endpoint.path] = {}

            operation = {
                "summary": endpoint.summary,
                "description": endpoint.description,
                "tags": endpoint.tags,
                "responses": {},
            }

            if endpoint.deprecated:
                operation["deprecated"] = True

            # Parameters
            if endpoint.parameters:
                operation["parameters"] = [
                    {
                        "name": p.name,
                        "in": p.location.value,
                        "required": p.required,
                        "description": p.description,
                        "schema": {
                            "type": p.param_type.value,
                            **({"default": p.default} if p.default is not None else {}),
                            **({"example": p.example} if p.example is not None else {}),
                            **({"enum": p.enum} if p.enum else {}),
                        },
                    }
                    for p in endpoint.parameters
                ]

            # Request body
            if endpoint.request_body:
                operation["requestBody"] = endpoint.request_body

            # Responses
            for response in endpoint.responses:
                resp_obj = {"description": response.description}

                if response.schema or response.example:
                    resp_obj["content"] = {
                        response.content_type: {
                            **({"schema": response.schema} if response.schema else {}),
                            **(
                                {"example": response.example}
                                if response.example
                                else {}
                            ),
                        }
                    }

                operation["responses"][str(response.status_code)] = resp_obj

            # Security
            if endpoint.security:
                operation["security"] = [{sec: []} for sec in endpoint.security]

            paths[endpoint.path][endpoint.method.lower()] = operation

        return paths

    def _generate_schemas(self) -> Dict[str, Any]:
        """Generate component schemas."""
        # Built-in schemas
        schemas = {
            "Article": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "Unique identifier"},
                    "title": {"type": "string", "description": "Article title"},
                    "content": {"type": "string", "description": "Article content"},
                    "url": {
                        "type": "string",
                        "format": "uri",
                        "description": "Source URL",
                    },
                    "source": {"type": "string", "description": "Source name"},
                    "date": {
                        "type": "string",
                        "format": "date",
                        "description": "Publication date",
                    },
                    "images": {
                        "type": "array",
                        "items": {"type": "string", "format": "uri"},
                    },
                },
                "required": ["id", "title", "url", "source"],
            },
            "UFOReport": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "location": {"type": "string"},
                    "date": {"type": "string"},
                    "shape": {"type": "string"},
                    "duration": {"type": "string"},
                    "source": {"type": "string"},
                },
                "required": ["id", "description", "location"],
            },
            "SearchResult": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "total": {"type": "integer"},
                    "results": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/Article"},
                    },
                    "facets": {"type": "object"},
                },
            },
            "QualityScore": {
                "type": "object",
                "properties": {
                    "content_id": {"type": "string"},
                    "overall_score": {"type": "number", "minimum": 0, "maximum": 100},
                    "level": {
                        "type": "string",
                        "enum": ["excellent", "good", "acceptable", "poor", "unusable"],
                    },
                    "issues": {"type": "array", "items": {"type": "string"}},
                    "suggestions": {"type": "array", "items": {"type": "string"}},
                },
            },
            "ScrapeStatus": {
                "type": "object",
                "properties": {
                    "session_id": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": ["running", "completed", "failed", "stopped"],
                    },
                    "progress": {"type": "number"},
                    "articles_scraped": {"type": "integer"},
                    "errors": {"type": "array", "items": {"type": "string"}},
                },
            },
            "Error": {
                "type": "object",
                "properties": {
                    "error": {"type": "string"},
                    "message": {"type": "string"},
                    "code": {"type": "integer"},
                },
                "required": ["error"],
            },
            "PaginatedResponse": {
                "type": "object",
                "properties": {
                    "data": {"type": "array"},
                    "total": {"type": "integer"},
                    "page": {"type": "integer"},
                    "per_page": {"type": "integer"},
                    "total_pages": {"type": "integer"},
                },
            },
        }

        # Merge with custom schemas
        schemas.update(self.schemas)

        return schemas

    def _register_builtin_endpoints(self):
        """Register built-in API endpoints."""
        # Add tags
        self.add_tag("Scraping", "Web scraping operations")
        self.add_tag("Articles", "Article management")
        self.add_tag("Search", "Search functionality")
        self.add_tag("Analytics", "Analytics and statistics")
        self.add_tag("UFO Reports", "UFO report management")
        self.add_tag("Images", "Image management")
        self.add_tag("Sources", "Data source management")
        self.add_tag("Auth", "Authentication and authorization")
        self.add_tag("Notifications", "Notification system")
        self.add_tag("System", "System operations")

        # === Auth Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/auth/login",
                method="POST",
                summary="User login",
                description="Authenticate user and receive access token",
                tags=["Auth"],
                request_body={
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "username": {"type": "string"},
                                    "password": {"type": "string"},
                                },
                                "required": ["username", "password"],
                            },
                            "example": {"username": "admin", "password": "password123"},
                        }
                    },
                },
                responses=[
                    APIResponse(
                        200,
                        "Login successful",
                        example={
                            "access_token": "eyJ...",
                            "refresh_token": "abc123...",
                            "expires_at": "2024-01-01T12:00:00Z",
                            "token_type": "bearer",
                        },
                    ),
                    APIResponse(401, "Invalid credentials"),
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/auth/me",
                method="GET",
                summary="Get current user",
                description="Get details of authenticated user",
                tags=["Auth"],
                security=["BearerAuth", "ApiKeyAuth"],
                responses=[
                    APIResponse(
                        200,
                        "User details",
                        example={
                            "id": "user123",
                            "username": "admin",
                            "email": "admin@example.com",
                            "role": "admin",
                        },
                    ),
                    APIResponse(401, "Not authenticated"),
                ],
            )
        )

        # === Scraping Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/scrape/start",
                method="POST",
                summary="Start scraping",
                description="Start a new scraping session",
                tags=["Scraping"],
                security=["BearerAuth", "ApiKeyAuth"],
                parameters=[
                    APIParameter(
                        name="sources",
                        location=ParameterLocation.QUERY,
                        param_type=ParameterType.ARRAY,
                        description="Source IDs to scrape (empty for all)",
                        required=False,
                    )
                ],
                responses=[
                    APIResponse(
                        200,
                        "Scraping started",
                        example={
                            "session_id": "sess_abc123",
                            "status": "running",
                            "sources": ["source1", "source2"],
                        },
                    ),
                    APIResponse(400, "Invalid request"),
                    APIResponse(409, "Scrape already in progress"),
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/scrape/stop",
                method="POST",
                summary="Stop scraping",
                description="Stop the current scraping session",
                tags=["Scraping"],
                security=["BearerAuth", "ApiKeyAuth"],
                responses=[
                    APIResponse(200, "Scraping stopped"),
                    APIResponse(404, "No active scrape"),
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/scrape/status",
                method="GET",
                summary="Get scrape status",
                description="Get current scraping session status",
                tags=["Scraping"],
                responses=[
                    APIResponse(
                        200,
                        "Status retrieved",
                        schema={"$ref": "#/components/schemas/ScrapeStatus"},
                    )
                ],
            )
        )

        # === Articles Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/articles",
                method="GET",
                summary="List articles",
                description="Get paginated list of articles",
                tags=["Articles"],
                parameters=[
                    APIParameter(
                        "page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        "Page number",
                        default=1,
                    ),
                    APIParameter(
                        "per_page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        "Items per page",
                        default=20,
                    ),
                    APIParameter(
                        "source",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by source",
                    ),
                    APIParameter(
                        "date_from",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by date (from)",
                    ),
                    APIParameter(
                        "date_to",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by date (to)",
                    ),
                ],
                responses=[
                    APIResponse(
                        200,
                        "Articles retrieved",
                        schema={"$ref": "#/components/schemas/PaginatedResponse"},
                    )
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/articles/{id}",
                method="GET",
                summary="Get article",
                description="Get single article by ID",
                tags=["Articles"],
                parameters=[
                    APIParameter(
                        "id",
                        ParameterLocation.PATH,
                        ParameterType.STRING,
                        "Article ID",
                        required=True,
                    )
                ],
                responses=[
                    APIResponse(
                        200,
                        "Article retrieved",
                        schema={"$ref": "#/components/schemas/Article"},
                    ),
                    APIResponse(404, "Article not found"),
                ],
            )
        )

        # === Search Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/search",
                method="GET",
                summary="Search content",
                description="Full-text search across all content",
                tags=["Search"],
                parameters=[
                    APIParameter(
                        "q",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Search query",
                        required=True,
                        example="UFO lights",
                    ),
                    APIParameter(
                        "type",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Content type filter",
                        enum=["article", "ufo_report", "image"],
                    ),
                    APIParameter(
                        "source",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by source",
                    ),
                    APIParameter(
                        "date_from",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Date range start",
                    ),
                    APIParameter(
                        "date_to",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Date range end",
                    ),
                    APIParameter(
                        "page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        "Page number",
                        default=1,
                    ),
                    APIParameter(
                        "per_page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        "Results per page",
                        default=20,
                    ),
                ],
                responses=[
                    APIResponse(
                        200,
                        "Search results",
                        schema={"$ref": "#/components/schemas/SearchResult"},
                    )
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/search/autocomplete",
                method="GET",
                summary="Search autocomplete",
                description="Get autocomplete suggestions",
                tags=["Search"],
                parameters=[
                    APIParameter(
                        "q",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Partial query",
                        required=True,
                        example="ufo sight",
                    )
                ],
                responses=[
                    APIResponse(
                        200,
                        "Suggestions",
                        example={
                            "suggestions": [
                                "ufo sighting",
                                "ufo sightings daily",
                                "ufo sighted",
                            ]
                        },
                    )
                ],
            )
        )

        # === Analytics Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/analytics/stats",
                method="GET",
                summary="Get statistics",
                description="Get overall statistics and metrics",
                tags=["Analytics"],
                responses=[
                    APIResponse(
                        200,
                        "Statistics retrieved",
                        example={
                            "total_articles": 1250,
                            "total_images": 3400,
                            "total_ufo_reports": 890,
                            "sources_active": 12,
                            "last_scrape": "2024-01-15T10:30:00Z",
                        },
                    )
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/analytics/trends",
                method="GET",
                summary="Get trends",
                description="Get content trends over time",
                tags=["Analytics"],
                parameters=[
                    APIParameter(
                        "days",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        "Number of days",
                        default=30,
                    ),
                    APIParameter(
                        "group_by",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Grouping",
                        enum=["day", "week", "month"],
                    ),
                ],
                responses=[APIResponse(200, "Trends data")],
            )
        )

        # === UFO Reports Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/ufo-reports",
                method="GET",
                summary="List UFO reports",
                description="Get paginated UFO reports",
                tags=["UFO Reports"],
                parameters=[
                    APIParameter(
                        "page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        default=1,
                    ),
                    APIParameter(
                        "per_page",
                        ParameterLocation.QUERY,
                        ParameterType.INTEGER,
                        default=20,
                    ),
                    APIParameter(
                        "location",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by location",
                    ),
                    APIParameter(
                        "shape",
                        ParameterLocation.QUERY,
                        ParameterType.STRING,
                        "Filter by shape",
                    ),
                ],
                responses=[APIResponse(200, "UFO reports retrieved")],
            )
        )

        # === Quality Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/quality/{content_type}/{id}",
                method="GET",
                summary="Get quality score",
                description="Get quality score for content",
                tags=["Analytics"],
                parameters=[
                    APIParameter(
                        "content_type",
                        ParameterLocation.PATH,
                        ParameterType.STRING,
                        required=True,
                        enum=["article", "ufo_report", "image"],
                    ),
                    APIParameter(
                        "id",
                        ParameterLocation.PATH,
                        ParameterType.STRING,
                        required=True,
                    ),
                ],
                responses=[
                    APIResponse(
                        200,
                        "Quality score",
                        schema={"$ref": "#/components/schemas/QualityScore"},
                    ),
                    APIResponse(404, "Content not found"),
                ],
            )
        )

        # === Notifications Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/notifications/test/{channel}",
                method="POST",
                summary="Test notification channel",
                description="Send a test notification",
                tags=["Notifications"],
                security=["BearerAuth"],
                parameters=[
                    APIParameter(
                        "channel",
                        ParameterLocation.PATH,
                        ParameterType.STRING,
                        required=True,
                        enum=["email", "slack", "discord", "telegram"],
                    )
                ],
                responses=[
                    APIResponse(200, "Test sent"),
                    APIResponse(400, "Channel not configured"),
                ],
            )
        )

        # === Sources Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/sources",
                method="GET",
                summary="List sources",
                description="Get all configured sources",
                tags=["Sources"],
                responses=[APIResponse(200, "Sources list")],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/sources/{id}",
                method="PUT",
                summary="Update source",
                description="Update source configuration",
                tags=["Sources"],
                security=["BearerAuth"],
                parameters=[
                    APIParameter(
                        "id",
                        ParameterLocation.PATH,
                        ParameterType.STRING,
                        required=True,
                    )
                ],
                responses=[
                    APIResponse(200, "Source updated"),
                    APIResponse(404, "Source not found"),
                ],
            )
        )

        # === System Endpoints ===
        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/system/health",
                method="GET",
                summary="Health check",
                description="Check system health",
                tags=["System"],
                responses=[
                    APIResponse(
                        200,
                        "System healthy",
                        example={
                            "status": "healthy",
                            "database": "connected",
                            "cache": "connected",
                            "uptime": 3600,
                        },
                    )
                ],
            )
        )

        self.add_endpoint(
            APIEndpoint(
                path="/api/v1/system/cache/clear",
                method="POST",
                summary="Clear cache",
                description="Clear all cached data",
                tags=["System"],
                security=["BearerAuth"],
                responses=[APIResponse(200, "Cache cleared")],
            )
        )


# =============================================================================
# Swagger UI Generator
# =============================================================================


def generate_swagger_ui_html(spec_url: str = "/api/docs/openapi.json") -> str:
    """Generate Swagger UI HTML page."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>XENODATA API Documentation</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
    <style>
        body {{ margin: 0; padding: 0; }}
        .swagger-ui .topbar {{ display: none; }}
        .swagger-ui .info {{ margin: 20px 0; }}
        .swagger-ui .info .title {{ color: #3b4151; }}
    </style>
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
        window.onload = function() {{
            SwaggerUIBundle({{
                url: "{spec_url}",
                dom_id: '#swagger-ui',
                presets: [
                    SwaggerUIBundle.presets.apis,
                    SwaggerUIBundle.SwaggerUIStandalonePreset
                ],
                layout: "BaseLayout",
                deepLinking: true,
                showExtensions: true,
                showCommonExtensions: true,
                defaultModelsExpandDepth: 2,
                defaultModelExpandDepth: 2,
                docExpansion: "list",
                filter: true,
                syntaxHighlight: {{
                    activate: true,
                    theme: "monokai"
                }}
            }});
        }};
    </script>
</body>
</html>"""


def generate_redoc_html(spec_url: str = "/api/docs/openapi.json") -> str:
    """Generate ReDoc HTML page."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>XENODATA API Documentation</title>
    <link href="https://fonts.googleapis.com/css?family=Montserrat:300,400,700|Roboto:300,400,700" rel="stylesheet">
    <style>
        body {{ margin: 0; padding: 0; }}
    </style>
</head>
<body>
    <redoc spec-url="{spec_url}"></redoc>
    <script src="https://cdn.redoc.ly/redoc/latest/bundles/redoc.standalone.js"></script>
</body>
</html>"""


# =============================================================================
# Flask Integration
# =============================================================================


def create_api_docs_routes(app, docs: APIDocumentation = None):
    """Create API documentation routes for Flask app."""
    from flask import jsonify, Response

    api_docs = docs or APIDocumentation()

    @app.route("/api/docs")
    @app.route("/api/docs/")
    def swagger_ui():
        """Swagger UI documentation."""
        return Response(
            generate_swagger_ui_html("/api/docs/openapi.json"), mimetype="text/html"
        )

    @app.route("/api/docs/redoc")
    def redoc_ui():
        """ReDoc documentation."""
        return Response(
            generate_redoc_html("/api/docs/openapi.json"), mimetype="text/html"
        )

    @app.route("/api/docs/openapi.json")
    def openapi_spec():
        """OpenAPI JSON specification."""
        return jsonify(api_docs.generate_openapi())

    @app.route("/api/docs/openapi.yaml")
    def openapi_yaml():
        """OpenAPI YAML specification."""
        try:
            import yaml

            spec = api_docs.generate_openapi()
            return Response(
                yaml.dump(spec, default_flow_style=False), mimetype="application/x-yaml"
            )
        except ImportError:
            return Response(
                json.dumps(api_docs.generate_openapi(), indent=2),
                mimetype="application/json",
            )


# =============================================================================
# Singleton Instance
# =============================================================================

_api_docs: Optional[APIDocumentation] = None


def get_api_documentation() -> APIDocumentation:
    """Get singleton API documentation instance."""
    global _api_docs
    if _api_docs is None:
        _api_docs = APIDocumentation()
    return _api_docs
