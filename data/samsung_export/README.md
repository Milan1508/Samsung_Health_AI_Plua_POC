# Samsung Health Real Data Export Directory

Place your exported Samsung Health `.zip` file (or the extracted folder) here.

### How to export from Samsung Health on your Galaxy Phone:
1. Open the **Samsung Health** app.
2. Tap the **Settings** gear icon (or profile -> settings).
3. Tap **Download personal data** (under "Account and sync" / "Privacy").
4. Enter your Samsung Account password and confirm download.
5. Once downloaded, you will receive a `.zip` archive (e.g. `samsunghealth_<username>_<date>.zip`).
6. Copy that `.zip` file (or its extracted contents) right into this directory (`data/samsung_export/`).

### How to ingest into the database:
Once the file is placed here, run:
```bash
python scripts/ingest_samsung_export.py
```
This will parse your real sleep, heart rate, HRV, and activity records into `data/telemetry.db` for the FastMCP server and agent.
