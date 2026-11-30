"""Small made up tables used only to check that the code works.

Nothing here is shipped with the app or shown in it. The layouts imitate the real downloads
(a title block above the header row, differently worded columns) so the loaders are exercised.
"""
import io

import pandas as pd


def sbti_xlsx() -> bytes:
    rows = [
        ["SBTi target dashboard", None, None, None, None, None, None, None],
        ["Exported for testing", None, None, None, None, None, None, None],
        [None] * 8,
        ["Company Name", "ISIN", "LEI", "Sector", "Near term - Target Status", "Near term - Target Classification",
         "Net-Zero Status", "Date updated"],
        ["Alpha Energy plc", "GB00AAAAAAA5", "", "Energy", "Targets set", "1.5C", "Targets set", "2026-03-01"],
        ["Beta Foods Ltd", "", "", "Food", "Committed", "", "", "2026-02-01"],
        ["Gamma Mining Inc", "", "", "Mining", "Removed", "", "", "2026-01-15"],
        ["Delta Retail SA", "FR00DDDDDDD1", "", "Retail", "Targets set", "Well-below 2C", "", "2026-03-10"],
        ["Delta Retail SA", "FR00DDDDDDD1", "", "Retail", "Committed", "", "", "2025-01-10"],  # duplicate, weaker
        ["Epsilon Chemicals AG", "", "", "Chemicals", "Targets set", "2C", "", "2026-02-20"],
    ]
    buffer = io.BytesIO()
    pd.DataFrame(rows).to_excel(buffer, header=False, index=False)
    return buffer.getvalue()


def tpi_mq_csv() -> bytes:
    text = (
        "Company Name,ISIN,Sector,Management Quality Level,Assessment Date\n"
        "Alpha Energy PLC,GB00AAAAAAA5,Oil & Gas,Level 4,2025-12-01\n"
        "Gamma Mining Incorporated,,Mining,Level 2,2025-12-01\n"
        "Zeta Utilities,,Electricity,Level 3,2025-12-01\n"
        "Delta Retail,,Retail,4STAR,2025-12-01\n"
    )
    return text.encode()


def tpi_cp_csv() -> bytes:
    text = (
        "Company Name,Sector,Carbon Performance Alignment 2027,Carbon Performance Alignment 2035\n"
        "Alpha Energy plc,Oil & Gas,Below 2 Degrees,1.5 Degrees\n"
        "Zeta Utilities,Electricity,National Pledges,Not Aligned\n"
        "Gamma Mining Inc,Mining,No or unsuitable disclosure,\n"
    )
    return text.encode()


def universe_csv() -> bytes:
    text = (
        "Constituent,ISIN,Weight %\n"
        "Alpha Energy plc,GB00AAAAAAA5,40\n"
        "Beta Foods,,20\n"
        "Gamma Mining Inc,,10\n"
        "Delta Retail SA,FR00DDDDDDD1,10\n"
        "Zeta Utilities,,10\n"
        "Omega Unknown Holdings,,10\n"
    )
    return text.encode()
