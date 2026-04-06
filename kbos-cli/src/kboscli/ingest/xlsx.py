from __future__ import annotations

from pathlib import Path

import openpyxl

from kboscli.ingest.adapters import ExtractedSegment, ExtractedText


class XLSXAdapter:
    name = "xlsx"

    def detect(self, path: Path) -> bool:
        return path.suffix.lower() == ".xlsx"

    def extract(self, path: Path) -> ExtractedText:
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        segments: list[ExtractedSegment] = []
        warnings: list[str] = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]

            lines: list[str] = []
            max_rows = 5000
            row_count = 0

            for row in ws.iter_rows(values_only=True):
                row_count += 1
                if row_count > max_rows:
                    warnings.append(f"sheet_truncated:{sheet_name}")
                    break

                vals = []
                for cell in row:
                    if cell is None:
                        vals.append("")
                    else:
                        vals.append(str(cell))

                # Keep empty rows minimal.
                if any(v.strip() for v in vals):
                    lines.append("\t".join(vals))

            text = "\n".join(lines).strip()
            if not text:
                continue

            segments.append(ExtractedSegment(text=text, locator={"sheet": sheet_name}))

        level = 2 if segments else 0
        return ExtractedText(segments=segments, level=level, title=None, warnings=warnings or None)
