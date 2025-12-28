from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, List
import asyncio
import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

class GoogleSheetsStore:
    def __init__(self, service_account_json: Path, sheet_id: str):
        self.service_account_json = service_account_json
        self.sheet_id = sheet_id
        self._client: Optional[gspread.Client] = None
        self._ss = None

    def _connect(self):
        creds = Credentials.from_service_account_file(self.service_account_json.as_posix(), scopes=SCOPES)
        self._client = gspread.authorize(creds)
        self._ss = self._client.open_by_key(self.sheet_id)

    async def ensure(self) -> None:
        await asyncio.to_thread(self._connect)

    async def append_row(self, worksheet: str, row: List[Any]) -> None:
        if not self._ss:
            await self.ensure()
        ws = await asyncio.to_thread(self._ss.worksheet, worksheet)
        await asyncio.to_thread(ws.append_row, row, value_input_option="USER_ENTERED")
