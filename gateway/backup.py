
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import db
import audit

BASE = Path(__file__).resolve().parent
BACKUP_ROOT = BASE / "backups"


def _database_backup(source: Path, destination: Path):
    if not source.exists():
        return False

    source_connection = sqlite3.connect(source)
    destination_connection = sqlite3.connect(destination)

    try:
        source_connection.backup(destination_connection)

        result = destination_connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        if result != "ok":
            raise RuntimeError(
                f"Integrity check failed for {source.name}: {result}"
            )

    finally:
        destination_connection.close()
        source_connection.close()

    return True


def create_backup():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = BACKUP_ROOT / timestamp

    folder.mkdir(parents=True, exist_ok=False)

    created = []

    databases = [
        ("corp.db", db.DB_PATH),
        ("audit.db", audit.DB_PATH)
    ]

    for name, source in databases:
        if _database_backup(source, folder / name):
            created.append(name)

    # Optional cloud backup through a synced folder.
    # Example: OneDrive, Google Drive or Dropbox.

    cloud_root = os.getenv(
        "DATAGATE_CLOUD_BACKUP_DIR", ""
    ).strip()

    cloud_status = "not configured"

    if cloud_root:
        target = Path(cloud_root).expanduser().resolve() / folder.name

        target.parent.mkdir(parents=True, exist_ok=True)

        shutil.copytree(folder, target)

        cloud_status = str(target)

    return {
        "backup_id": folder.name,
        "files": created,
        "local_path": str(folder),
        "cloud_status": cloud_status
    }


def list_backups():
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)

    result = []

    for folder in sorted(BACKUP_ROOT.iterdir(), reverse=True):
        if folder.is_dir():
            result.append({
                "backup_id": folder.name,
                "files": sorted(
                    file.name for file in folder.glob("*.db")
                )
            })

    return result


def restore_backup(backup_id):
    # Prevent a user from supplying an arbitrary filesystem path.

    if (
        not backup_id
        or Path(backup_id).name != backup_id
        or not backup_id.replace("_", "").isalnum()
    ):
        raise ValueError("Invalid backup ID")

    folder = BACKUP_ROOT / backup_id

    if not folder.is_dir():
        raise FileNotFoundError("Backup not found")

    restored = []

    databases = [
        ("corp.db", db.DB_PATH),
        ("audit.db", audit.DB_PATH)
    ]

    for name, destination in databases:
        source = folder / name

        if source.exists():
            check_connection = sqlite3.connect(source)

            try:
                status = check_connection.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

                if status != "ok":
                    raise RuntimeError(
                        f"{name} failed integrity check"
                    )

            finally:
                check_connection.close()

            temporary_file = destination.with_suffix(".restore.tmp")

            shutil.copy2(source, temporary_file)
            os.replace(temporary_file, destination)

            restored.append(name)

    if not restored:
        raise RuntimeError(
            "No database files were found in this backup"
        )

    return restored
