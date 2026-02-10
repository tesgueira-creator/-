"""
PlanFlow - FastAPI Backend Application
Main entry point for the API
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database.database import engine, Base
from app.routers import tasks

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI application
app = FastAPI(
    title="PlanFlow API",
    description="Backend API for PlanFlow - Your life in one place",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Configure CORS - Allow requests from React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite default port
        "http://127.0.0.1:5173",
        "http://localhost:3000",  # Alternative React port
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(tasks.router)

@app.get("/")
def read_root():
    """
    Health check endpoint
    """
    return {
        "message": "PlanFlow Backend está a funcionar! 🚀",
        "status": "online",
        "version": "1.0.0"
    }

@app.get("/api/health")
def health_check():
    """
    Detailed health check endpoint
    """
    return {
        "status": "healthy",
        "service": "planflow-backend",
        "database": "connected"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
