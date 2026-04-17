"""Device connection and upload/download API routes."""

from fastapi import APIRouter, HTTPException
from kpx6b.device import KPX6BDevice, DeviceNotFoundError

router = APIRouter()


@router.get("/status")
async def device_status():
    import web.main as wm
    return {
        "connected": wm.device is not None and wm.device.connected,
        "config_loaded": wm.current_config is not None,
        "config_size": len(wm.current_config) if wm.current_config else 0,
    }


@router.post("/reconnect")
async def reconnect():
    import web.main as wm
    # Close existing
    if wm.device:
        wm.device.__exit__(None, None, None)
        wm.device = None

    try:
        wm.device = KPX6BDevice()
        wm.device.__enter__()
        config_data, _, info = wm.device.read_config()
        wm.current_config = bytearray(config_data)
        return {"status": "connected", "config_size": len(wm.current_config)}
    except (DeviceNotFoundError, Exception) as e:
        wm.device = None
        wm.current_config = None
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/upload")
async def upload_to_device():
    """Write current config to device."""
    import web.main as wm
    if not wm.device or not wm.device.connected:
        raise HTTPException(status_code=503, detail="Device not connected")
    if not wm.current_config:
        raise HTTPException(status_code=400, detail="No config loaded")

    try:
        wm.device.write_config(bytes(wm.current_config))
        return {"status": "uploaded", "size": len(wm.current_config)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/download")
async def download_from_device():
    """Read config from device."""
    import web.main as wm
    if not wm.device or not wm.device.connected:
        raise HTTPException(status_code=503, detail="Device not connected")

    try:
        config_data, _, info = wm.device.read_config()
        wm.current_config = bytearray(config_data)
        return {"status": "downloaded", "size": len(wm.current_config)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
