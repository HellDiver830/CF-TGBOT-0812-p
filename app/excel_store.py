from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional
import asyncio

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.worksheet import Worksheet

SUMMARY_HEADERS = [
    "City", "Point",
    "Last Open Date", "Cash Morning", "Open Sent At",
    "Last Close Date", "Cash Close", "Revenue", "Conversion", "YDS Clients", "YDS Sales", "Close Sent At",
    "Last Employee",
]
ARCHIVE_HEADERS = [
    "Type", "City", "Point", "Report Date", "Employee",
    "Cash Morning", "Cash Close", "Revenue", "Conversion", "YDS Clients", "YDS Sales",
    "Sent At", "Photo File ID",
]
SUGGEST_HEADERS = ["Created At", "Employee", "Text"]
WEEKLY_HEADERS = ["Sent At", "Employee", "City", "Point", "Week Start", "Data JSON"]

class ExcelStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = asyncio.Lock()

    def _ensure_sheet(self, wb: Workbook, name: str, headers: list[str]) -> Worksheet:
        if name in wb.sheetnames:
            ws = wb[name]
        else:
            ws = wb.create_sheet(name)
        if ws.max_row < 1:
            ws.append(headers)
        if ws.max_row == 1 and [ws.cell(1, i+1).value for i in range(len(headers))] != headers:
            ws.insert_rows(1)
            ws.append(headers)
        return ws

    def _ensure(self, wb: Workbook) -> None:
        self._ensure_sheet(wb, "Points_Group1", SUMMARY_HEADERS)
        self._ensure_sheet(wb, "Points_Group2", SUMMARY_HEADERS)
        self._ensure_sheet(wb, "Archive_Group1", ARCHIVE_HEADERS)
        self._ensure_sheet(wb, "Archive_Group2", ARCHIVE_HEADERS)
        self._ensure_sheet(wb, "Suggestions", SUGGEST_HEADERS)
        self._ensure_sheet(wb, "WeeklyReports", WEEKLY_HEADERS)

        if "Sheet" in wb.sheetnames and len(wb.sheetnames) > 1:
            del wb["Sheet"]

    def _load(self) -> Workbook:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        wb = load_workbook(self.path.as_posix()) if self.path.exists() else Workbook()
        self._ensure(wb)
        return wb

    def _find_row(self, ws: Worksheet, city: str, point: str) -> Optional[int]:
        for r in range(2, ws.max_row + 1):
            c = ws.cell(row=r, column=1).value
            p = ws.cell(row=r, column=2).value
            if str(c) == city and str(p) == point:
                return r
        return None

    def _upsert_summary_open(self, ws: Worksheet, city: str, point: str, employee: str, report_date: str, cash_morning: float, sent_at: str) -> None:
        row = self._find_row(ws, city, point)
        if row is None:
            ws.append([city, point] + [""] * (len(SUMMARY_HEADERS) - 2))
            row = ws.max_row
        ws.cell(row=row, column=3).value = report_date
        ws.cell(row=row, column=4).value = cash_morning
        ws.cell(row=row, column=5).value = sent_at
        ws.cell(row=row, column=13).value = employee

    def _upsert_summary_close(self, ws: Worksheet, city: str, point: str, employee: str, report_date: str, cash_close: float, revenue: float, conversion: float, yds_clients: int, yds_sales: int, sent_at: str) -> None:
        row = self._find_row(ws, city, point)
        if row is None:
            ws.append([city, point] + [""] * (len(SUMMARY_HEADERS) - 2))
            row = ws.max_row
        ws.cell(row=row, column=6).value = report_date
        ws.cell(row=row, column=7).value = cash_close
        ws.cell(row=row, column=8).value = revenue
        ws.cell(row=row, column=9).value = conversion
        ws.cell(row=row, column=10).value = yds_clients
        ws.cell(row=row, column=11).value = yds_sales
        ws.cell(row=row, column=12).value = sent_at
        ws.cell(row=row, column=13).value = employee

    async def write_open(self, group: int, city: str, point: str, employee: str, report_date: str, cash_morning: float, sent_at: str, photo_file_id: str) -> None:
        async with self._lock:
            wb = await asyncio.to_thread(self._load)
            sum_ws = wb["Points_Group1" if group == 1 else "Points_Group2"]
            arc_ws = wb["Archive_Group1" if group == 1 else "Archive_Group2"]
            self._upsert_summary_open(sum_ws, city, point, employee, report_date, cash_morning, sent_at)
            arc_ws.append(["OPEN", city, point, report_date, employee, cash_morning, "", "", "", "", "", sent_at, photo_file_id])
            await asyncio.to_thread(wb.save, self.path.as_posix())

    async def write_close(self, group: int, city: str, point: str, employee: str, report_date: str, cash_close: float, revenue: float, conversion: float, yds_clients: int, yds_sales: int, sent_at: str, photo_file_id: str) -> None:
        async with self._lock:
            wb = await asyncio.to_thread(self._load)
            sum_ws = wb["Points_Group1" if group == 1 else "Points_Group2"]
            arc_ws = wb["Archive_Group1" if group == 1 else "Archive_Group2"]
            self._upsert_summary_close(sum_ws, city, point, employee, report_date, cash_close, revenue, conversion, yds_clients, yds_sales, sent_at)
            arc_ws.append(["CLOSE", city, point, report_date, employee, "", cash_close, revenue, conversion, yds_clients, yds_sales, sent_at, photo_file_id])
            await asyncio.to_thread(wb.save, self.path.as_posix())

    async def write_suggestion(self, created_at: str, employee: str, text: str) -> None:
        async with self._lock:
            wb = await asyncio.to_thread(self._load)
            ws = wb["Suggestions"]
            ws.append([created_at, employee, text])
            await asyncio.to_thread(wb.save, self.path.as_posix())

    async def write_weekly(self, sent_at: str, employee: str, city: str, point: str, week_start: str, data_json: str) -> None:
        async with self._lock:
            wb = await asyncio.to_thread(self._load)
            ws = wb["WeeklyReports"]
            ws.append([sent_at, employee, city, point, week_start, data_json])
            await asyncio.to_thread(wb.save, self.path.as_posix())
