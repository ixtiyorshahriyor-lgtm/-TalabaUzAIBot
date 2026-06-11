"""
File manager — downloads and stores order files to disk.

Directory layout:
  media/orders/<order_id>/
      input/          ← files uploaded BY USER (description attachments)
      output/         ← completed files uploaded BY ADMIN
"""
import logging
import os
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

MEDIA_ROOT = Path("media/orders")


def _order_dir(order_id: int, subfolder: str) -> Path:
    path = MEDIA_ROOT / str(order_id) / subfolder
    path.mkdir(parents=True, exist_ok=True)
    return path


def _timestamped_name(original_name: str | None) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = (original_name or "file").replace("/", "_").replace("\\", "_")
    return f"{ts}_{safe}"


async def save_admin_file(bot, order_id: int, file_id: str, file_name: str | None) -> str:
    """
    Download the completed file from Telegram and save to disk.
    Returns local path string.
    """
    dest_dir = _order_dir(order_id, "output")
    local_name = _timestamped_name(file_name)
    local_path = dest_dir / local_name

    await bot.download(file_id, destination=str(local_path))
    logger.info("Saved admin file: %s", local_path)
    return str(local_path)


async def save_user_file(bot, order_id: int, file_id: str, file_name: str | None) -> str:
    """
    Download a file attached by the user and save to disk.
    Returns local path string.
    """
    dest_dir = _order_dir(order_id, "input")
    local_name = _timestamped_name(file_name)
    local_path = dest_dir / local_name

    await bot.download(file_id, destination=str(local_path))
    logger.info("Saved user file: %s", local_path)
    return str(local_path)


def get_order_output_files(order_id: int) -> list[dict]:
    """List all completed (output) files for an order."""
    out_dir = MEDIA_ROOT / str(order_id) / "output"
    if not out_dir.exists():
        return []
    files = []
    for p in sorted(out_dir.iterdir()):
        if p.is_file():
            files.append({
                "name": p.name,
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024, 1),
            })
    return files


def get_order_input_files(order_id: int) -> list[dict]:
    """List all files submitted by the user for an order."""
    in_dir = MEDIA_ROOT / str(order_id) / "input"
    if not in_dir.exists():
        return []
    files = []
    for p in sorted(in_dir.iterdir()):
        if p.is_file():
            files.append({
                "name": p.name,
                "path": str(p),
                "size_kb": round(p.stat().st_size / 1024, 1),
            })
    return files


def delete_order_files(order_id: int):
    """Delete all files for an order (use with caution)."""
    import shutil
    order_dir = MEDIA_ROOT / str(order_id)
    if order_dir.exists():
        shutil.rmtree(order_dir)
        logger.info("Deleted files for order #%s", order_id)
