import asyncio
from contextlib import asynccontextmanager
import os
import time
from pathlib import Path
from typing import Any, Dict, List

from fastapi import Body, FastAPI, File, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from paracache_server.core.errors import catch_errors, setup_exception_handlers
from paracache_server.core.errors.exceptions import SessionNotFoundError
from paracache_server.core.logging import get_logger
from .server_backend import ServerBackend

logger = get_logger(__name__)  


def create_app(host: str, port: int) -> FastAPI:
    """
    Create and configure FastAPI application

    Args:
        host (str): Server host address
        port (int): Server port number

    Returns:
        FastAPI: Configured application instance
    """
    app = FastAPI(
        title="Paracache Server Service",
        description="Server-facing API for Paracache platform",
    )

    # Configure application state
    app.state.host = host
    app.state.port = port
    app.state.backend = ServerBackend(base_url=f"http://{host}:{port}")

    # Register exception handlers
    setup_exception_handlers(app, include_context=True)

    # Register routes
    _register_routes(app)

    return app

def _register_routes(app: FastAPI):
    """
    Register all API routes

    Args:
        app (FastAPI): FastAPI application instance
    """

    @app.post("/create_session")
    @catch_errors()
    async def create_session(uid: str , user_backend_url: str) -> JSONResponse:
        """API endpoint for creating user session.

        1. Register current server with user backend; throw exception if registration fails.
        2. Create server session; catch and return corresponding HTTP error if session creation fails.
        3. Return JSONResponse indicating successful session creation on success.

        Args:
            uid (str): User ID for the session.
            user_backend_url (str): URL of user backend.

        Returns:
            JSONResponse: Response indicating success status and details of session creation.
        """
        await app.state.backend.register_user(uid, user_backend_url)
        return JSONResponse(content={
            "status": "success",
            "message": "Session created successfully"
        })

    @app.get("/server_session_info/{uid}")
    @catch_errors()
    async def get_server_session_info(uid: str) -> Dict[str, Any]:
        """API endpoint for getting server session information for specified uid.

        1. Call server_backend.get_session_info to get detailed information including uid, callback URL and temp directory path.
        2. Return HTTP 404 error if specified session not found; return HTTP 500 error for other exceptions.

        Args:
            uid (str): User ID for the session.

        Returns:
            Dict[str, Any]: Session information.
        """
        session_info = await app.state.backend.get_session_info(uid)
        return session_info


    @app.get("/server_all_info")
    @catch_errors()
    async def get_all_server_session_info() -> Dict[str, Any]:
        """API endpoint for getting all server session information.

        1. Call backend.get_all_sessions_info to get detailed information for all sessions.
        2. Return HTTP 500 error and log error on exceptions.

        Returns:
            Dict[str, Any]: Detailed information for all sessions, returned as dictionary.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        session_infos = app.state.backend.get_all_sessions_info()
        return {"sessions": session_infos}  # Wrap as dictionary to match return type


    @app.post("/upload")
    @catch_errors()
    async def upload_file(uid: str, file: UploadFile = File(...)) -> JSONResponse:
        """API endpoint for file upload.

        1. Asynchronously read uploaded file content.
        2. Call backend.receive_file to handle file storage logic, throw corresponding exception if problems occur.
        3. Return JSON response indicating successful file upload on success.

        Args:
            uid (str): User ID for the session.
            file (UploadFile): File to upload.

        Returns:
            JSONResponse: Response indicating file upload status.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        content = await file.read()
        await app.state.backend.receive_file(uid, file.filename, content)
        return JSONResponse(content={
            "status": "success",
            "message": "File uploaded to server successfully"
        })

    @app.post("/prepare_file")
    @catch_errors()
    async def prepare_file(uid: str, filename: str) -> JSONResponse:
        """API endpoint for requesting file preparation.

        1. Call backend.prepare_file to complete file preparation; throw exception if session doesn't exist or file source not found.
        2. Catch exceptions thrown by backend layer and convert to corresponding HTTP response.
        3. Return successful file preparation response on success.

        Args:
            uid (str): User ID for the session.
            filename (str): Filename to prepare.

        Returns:
            JSONResponse: Response indicating file preparation status.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        await app.state.backend.prepare_file(uid, filename)
        return JSONResponse(content={
            "status": "success",
            "message": f"File {filename} prepared at server successfully"
        })

    @app.get("/files/{uid}/{filename}")
    @catch_errors()
    async def serve_file(uid: str, filename: str) -> FileResponse:
        """API endpoint for providing file access service.

        1. Get session information through backend; catch and return 404 error if session doesn't exist.
        2. Construct file path and check if file exists; return 404 error if not exists.
        3. Return FileResponse for file transmission on success.

        Args:
            uid (str): User ID for the session.
            filename (str): Filename to serve.

        Returns:
            FileResponse: Response containing requested file.

        Raises:
            HTTPException: 404 if file not found.
        """
        session = app.state.backend._get_session(uid)  # May raise SessionNotFoundError
        file_path = Path(session.temp_dir.name) / filename

        if not file_path.exists():
            raise FileNotFoundError(filename)

        return FileResponse(str(file_path))

    @app.post("/tool_api")
    @catch_errors()
    async def tool_api(user_url:str ,uid: str, tool_endpoint: str, method: str, params: Dict[str, Any] = None):
        """
        API endpoint: Tool API
        1. Execute corresponding logic based on passed tool name and method
        2. Return tool execution results
        """
        logger.debug(f"user_url={user_url}, uid={uid}, tool_endpoint={tool_endpoint}, method={method}, params={params}")

        result = await app.state.backend.tool_api(user_url, uid, tool_endpoint, method, params)
        
        return result


    @app.post("/end_session")
    @catch_errors()
    async def end_session(uid: str) -> JSONResponse:
        """API endpoint for ending user session and cleaning up related resources.

        Call backend.cleanup_session to execute session cleanup tasks, if errors occur,
        catch exceptions and convert to appropriate HTTP response.

        Args:
            uid (str): User ID for the session.

        Returns:
            JSONResponse: Response indicating session end status.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        await app.state.backend.cleanup_session(uid)
        return JSONResponse(content={
            "status": "success",
            "message": f"End up session {uid} successfully"
        })

    @app.post("/cleanup_all_sessions")
    @catch_errors()
    async def cleanup_all_sessions() -> JSONResponse:
        """API endpoint for cleaning up all user sessions on server and releasing related resources.

        Call backend.cleanup_all_sessions to execute session cleanup tasks, if errors occur,
        catch exceptions and convert to appropriate HTTP response.

        Returns:
            JSONResponse: Response indicating cleanup all sessions status.

        Raises:
            HTTPException: 500 due to internal errors.
        """
        result = await app.state.backend.cleanup_all_sessions()
        return JSONResponse(content={
            "status": "success",
            "message": result
        })
