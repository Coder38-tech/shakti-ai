import os
import requests
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

IBTRACS_NI_URL = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv"

def download_ibtracs():
    raw_dir = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
    os.makedirs(raw_dir, exist_ok=True)
    
    file_path = os.path.join(raw_dir, "ibtracs_ni.csv")
    
    if os.path.exists(file_path):
        logger.info(f"IBTrACS file already exists at {file_path}. Skipping download.")
        return
        
    logger.info(f"Downloading IBTrACS North Indian Ocean dataset from {IBTRACS_NI_URL}...")
    try:
        response = requests.get(IBTRACS_NI_URL, stream=True, timeout=10)
        response.raise_for_status()
        
        with open(file_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                
        logger.info(f"Successfully downloaded IBTrACS dataset to {file_path}")
    except Exception as e:
        logger.error(f"Failed to download dataset: {e}")
        # Remove partial file
        if os.path.exists(file_path):
            os.remove(file_path)
        import sys
        sys.exit(1)

if __name__ == "__main__":
    download_ibtracs()
