from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import os

import yaml
from dotenv import load_dotenv

@dataclass(frozen=True)
class PointCfg:
    city: str
    name: str
    group: int
    timezone: str
    open_deadline: str
    close_deadline: str

@dataclass(frozen=True)
class BotConfig:
    token: str
    db_path: Path
    excel_path: Path
    google_service_account_json: Optional[Path]
    google_sheet_id: Optional[str]
    admin_ids: List[int]
    manager_chat_ids: List[int]
    points: List[PointCfg]

def _parse_int_list(value: str | None) -> List[int]:
    if not value:
        return []
    out: List[int] = []
    for p in value.split(","):
        p = p.strip()
        if not p:
            continue
        out.append(int(p))
    return out

def load_points(points_path: Path) -> List[PointCfg]:
    raw = yaml.safe_load(points_path.read_text(encoding="utf-8"))
    points: List[PointCfg] = []
    for c in raw.get("cities", []):
        city_name = str(c["name"])
        tz = str(c.get("timezone", "UTC"))
        for p in c.get("points", []):
            points.append(
                PointCfg(
                    city=city_name,
                    name=str(p["name"]),
                    group=int(p.get("group", 1)),
                    timezone=str(p.get("timezone", tz)),
                    open_deadline=str(p.get("open_deadline", "11:00")),
                    close_deadline=str(p.get("close_deadline", "22:00")),
                )
            )
    return points

def load_config() -> BotConfig:
    load_dotenv()

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is missing in .env")

    db_path = Path(os.getenv("DATABASE_PATH", "./data/bot.sqlite3")).resolve()
    excel_path = Path(os.getenv("EXCEL_PATH", "./data/cf_reports.xlsx")).resolve()

    gs_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    gs_id = os.getenv("GOOGLE_SHEET_ID", "").strip()

    points_path = Path("./data/points.yaml").resolve()
    points = load_points(points_path)

    return BotConfig(
        token=token,
        db_path=db_path,
        excel_path=excel_path,
        google_service_account_json=(Path(gs_json).resolve() if gs_json else None),
        google_sheet_id=(gs_id if gs_id else None),
        admin_ids=_parse_int_list(os.getenv("ADMIN_IDS")),
        manager_chat_ids=_parse_int_list(os.getenv("MANAGER_CHAT_IDS")),
        points=points,
    )

def list_cities(points: List[PointCfg]) -> List[str]:
    return sorted({p.city for p in points})

def list_points_for_city(points: List[PointCfg], city: str) -> List[str]:
    return sorted([p.name for p in points if p.city == city])

def get_point(points: List[PointCfg], city: str, point: str) -> PointCfg:
    for p in points:
        if p.city == city and p.name == point:
            return p
    raise KeyError(f"Unknown point: {city} / {point}")
