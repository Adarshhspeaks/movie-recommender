import zipfile

import requests

from src.config import DATA_DIR, DATA_FALLBACK_URL, DATA_URL, RAW_DIR


def _safe_extract(archive: zipfile.ZipFile, dest_dir) -> None:
    """Extract zip members safely, normalizing Windows backslashes on Linux."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    for member in archive.infolist():
        normalized = member.filename.replace("\\", "/")
        if not normalized or normalized.endswith("/"):
            continue
        target_path = dest_dir / normalized
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(member) as src, open(target_path, "wb") as dst:
            dst.write(src.read())


def download_data():
    if (RAW_DIR / "movies.csv").exists():
        print("Data already downloaded")
        return
    DATA_DIR.mkdir(exist_ok=True)
    zip_path = DATA_DIR / "movielens.zip"
    urls = (DATA_URL, DATA_FALLBACK_URL)
    last_error = None
    for url in urls:
        try:
            response = requests.get(url, timeout=12)
            response.raise_for_status()
            zip_path.write_bytes(response.content)
            with zipfile.ZipFile(zip_path) as archive:
                _safe_extract(archive, DATA_DIR)
            zip_path.unlink()
            if not (RAW_DIR / "movies.csv").exists():
                raise FileNotFoundError(f"movies.csv missing after extracting {url}")
            print(f"Saved to {RAW_DIR} from {url}")
            return
        except Exception as exc:
            last_error = exc
            if zip_path.exists():
                zip_path.unlink()
    raise RuntimeError(f"Failed to download dataset from all sources: {last_error}")


if __name__ == "__main__":
    download_data()
