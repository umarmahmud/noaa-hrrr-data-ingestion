import os
import boto3
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError
from concurrent.futures import ThreadPoolExecutor
import argparse
from dotenv import load_dotenv
from tqdm import tqdm

load_dotenv()

S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME")
FORECAST_RUN = os.getenv("FORECAST_RUN")
GRIB_DIR = f'{os.getcwd()}/grib_files'
MAX_WORKERS_THREADS = int(os.getenv("MAX_WORKERS_THREADS"))

parser = argparse.ArgumentParser(description="Parse GRIB data with parameters")
parser.add_argument('--run-date', type=str, required=True,
                    help='Run date in YYYY-MM-DD format')
parser.add_argument('--num-hours', type=int, required=True,
                    help='Number of hours (1-48)')
args = parser.parse_args()

def get_download_paths(date, num_hours):
    paths = [(f'hrrr.{date}/conus/hrrr.{FORECAST_RUN}.wrfsfcf{hr:02}.grib2', f'{date}-hrrr.{FORECAST_RUN}.wrfsfcf{hr:02}.grib2') for hr in range(num_hours)]
    return paths


def download_grib_file(bucket_key, filename):
    # prevents multiple downloads
    # prepends filename with 'new' so the parse function will only process downloaded files
    if os.path.exists(f'{GRIB_DIR}/{filename}'):
        return
    try:
        download_path = f'{GRIB_DIR}/new-{filename}'
        s3 = boto3.client('s3', config=Config(signature_version=UNSIGNED))
        s3.download_file(S3_BUCKET_NAME, bucket_key, download_path)
    except ClientError as e:
        print(f"Download failed: {e}")


def main():
    os.makedirs(GRIB_DIR, exist_ok=True)
    paths = get_download_paths(args.run_date, args.num_hours)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_THREADS) as executor:
        list(tqdm(
            executor.map(lambda args: download_grib_file(*args), paths),
            total=len(paths),
            desc="Downloading GRIB files"
        ))


if __name__ == "__main__":
    main()