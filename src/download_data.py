import zipfile
from urllib.request import urlretrieve

from src.config import DATA_DIR, DATA_URL, RAW_DIR


def download_data():
    if RAW_DIR.exists():
        print("Data already downloaded")
        return
    DATA_DIR.mkdir(exist_ok=True)
    zip_path = DATA_DIR / "movielens.zip"
    urlretrieve(DATA_URL, zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(DATA_DIR)
    zip_path.unlink()
    print(f"Saved to {RAW_DIR}")


if __name__ == "__main__":
    download_data()
