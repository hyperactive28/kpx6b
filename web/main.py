"""KPX6B Web Configuration Tool - FastAPI application."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from kpx6b.device import KPX6BDevice, DeviceNotFoundError

# Global device reference
device: KPX6BDevice | None = None
current_config: bytearray | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global device, current_config
    try:
        device = KPX6BDevice()
        device.__enter__()
        print(f"KPX6B connected at {device._path}")
        # Don't read config on startup — let user trigger it via UI
        # Reading takes ~10 seconds due to ~1843 packets
    except (DeviceNotFoundError, Exception) as e:
        print(f"KPX6B not connected: {e}")
        device = None
    yield
    if device:
        device.__exit__(None, None, None)


app = FastAPI(title="KPX6B Configurator", lifespan=lifespan)

static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def index():
    return FileResponse(os.path.join(static_dir, "index.html"))


# Import API routes
from web.api.device_routes import router as device_router
from web.api.config_routes import router as config_router

app.include_router(device_router, prefix="/api/device")
app.include_router(config_router, prefix="/api/config")
