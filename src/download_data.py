import zipfile

import requests

from src.config import DATA_DIR, DATA_FALLBACK_URL, DATA_URL, RAW_DIR


def download_data():
    if RAW_DIR.exists():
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
                archive.extractall(DATA_DIR)
            zip_path.unlink()
            print(f"Saved to {RAW_DIR} from {url}")
            return
        except Exception as exc:
            last_error = exc
            if zip_path.exists():
                zip_path.unlink()
    raise RuntimeError(f"Failed to download dataset from all sources: {last_error}")


if __name__ == "__main__":
    download_data()
