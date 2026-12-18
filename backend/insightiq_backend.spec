# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = []
datas += collect_data_files("duckdb")
datas += collect_data_files("reportlab")
datas += collect_data_files("certifi")

hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("fastapi")
hiddenimports += collect_submodules("pydantic")
hiddenimports += collect_submodules("sqlalchemy")
hiddenimports += collect_submodules("openpyxl")
hiddenimports += collect_submodules("xlrd")
hiddenimports += collect_submodules("reportlab")
hiddenimports += collect_submodules("duckdb")
hiddenimports += [
    "bcrypt",
    "jwt",
    "cryptography",
    "psycopg2",
    "redis",
    "google.genai",
    "httpx",
    "python_multipart",
    "multipart",
    "sklearn.ensemble",
    "sklearn.linear_model",
    "sklearn.metrics",
    "sklearn.tree",
    "sklearn.utils",
    "scipy.stats",
    "qdrant_client",
    "qdrant_client.local",
    "qdrant_client.local.qdrant_local",
    "qdrant_client.http",
    "clickhouse_connect",
    "clickhouse_connect.driver",
    "clickhouse_connect.driverc",
    "clickhouse_connect.driverc.dataconv",
    "clickhouse_connect.driverc.buffer",
    "clickhouse_connect.driverc.sqlscan",
    "clickhouse_connect.driverc.npconv",
]

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "pytest", "pyarrow"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="insightiq-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="insightiq-backend",
)
