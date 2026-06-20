from pathlib import Path

from fastapi.responses import FileResponse

FAVICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "images" / "favicon.ico"


def favicon_response() -> FileResponse:
    return FileResponse(
        FAVICON_PATH,
        media_type="image/x-icon",
    )
