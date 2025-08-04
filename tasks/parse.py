import os
import datetime
from eccodes import codes_get_array, codes_get_values, codes_grib_new_from_file, codes_release, codes_get
from concurrent.futures import ProcessPoolExecutor, as_completed
import re
import pandas as pd
import argparse
from dotenv import load_dotenv
import ast
import time
from tqdm import tqdm

load_dotenv()

VAR_LOOKUP_DICT = {
    'surface_pressure': 'sp',
    'surface_roughness': 'fsr',
    'visible_beam_downward_solar_flux': 'vbdsf',
    'visible_diffuse_downward_solar_flux': 'vddsf',
    'temperature_2m': '2t',
    'dewpoint_2m': '2d',
    'relative_humidity_2m': '2r',
    'u_component_wind_10m': '10u',
    'u_component_wind_80m': '80u',
    'v_component_wind_10m': '10v',
    'v_component_wind_80m': '80v',
}
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME")
FORECAST_RUN = os.getenv("FORECAST_RUN")
GRIB_DIR = f'{os.getcwd()}/grib_files'
PARQUET_DIR = f'{os.getcwd()}/parquet_files'
MAX_WORKERS_PROC = int(os.getenv("MAX_WORKERS_PROC"))

parser = argparse.ArgumentParser(description="Parse GRIB data with parameters")
parser.add_argument('--run-date', type=str, required=True,
                    help='Run date in YYYY-MM-DD format')
parser.add_argument('--variables', type=str, required=True,
                    help='Comma-separated list of variables')
parser.add_argument('--num-hours', type=int, required=True,
                    help='Number of hours (1-48)')
parser.add_argument('--coordinates', type=str, required=True,
                    help='Coordinates')
args = parser.parse_args()

# Convert variables to list
variables_list = args.variables.split(',')
requested_vars = {var:VAR_LOOKUP_DICT[var] for var in variables_list}

# convert list-like string to list
coords_list = ast.literal_eval(args.coordinates)

def parse_grib_file(file_path, lat, lon):
    data_arr = []
    match = re.search(r"wrfsfcf(\d+)", file_path)
    if match:
        num_hour = match.group(1)
    with open(file_path, "rb") as f:
        while True:
            gid = codes_grib_new_from_file(f)
            if gid is None:
                break
            param = codes_get(gid, 'shortName')
            data = {}

            for k, v in requested_vars.items():
                if v == param:
                    data['variable'] = k
                    run_date = codes_get(gid, 'dataDate')
                    run_time = codes_get(gid, 'dataTime')
                    valid_date = codes_get(gid, 'validityDate')
                    valid_time = codes_get(gid, 'validityTime') 
                    run_timestamp = datetime.datetime.strptime(f"{run_date:08d}{run_time:04d}", "%Y%m%d%H%M")
                    valid_timestamp = datetime.datetime.strptime(f"{valid_date:08d}{valid_time:04d}", "%Y%m%d%H%M")
                    lats = codes_get_array(gid, 'latitudes')
                    lons = codes_get_array(gid, 'longitudes')
                    values = codes_get_values(gid)
                    # Find nearest point
                    dist = (lats - lat)**2 + (lons - lon)**2
                    idx = dist.argmin()
                    data['value'] = "{:.3f}".format(values[idx])
                    data['run_time_utc'] = run_timestamp.strftime("%Y-%m-%d %H:%M")
                    data['valid_time_utc'] = valid_timestamp.strftime("%Y-%m-%d %H:%M")
                    data['latitude'] = lat
                    data['longitude'] = lon
                    data['source_s3'] = f"s3://{S3_BUCKET_NAME}.s3.amazonaws.com/hrrr.{args.run_date}/conus/hrrr.{FORECAST_RUN}.wrfsfcf{num_hour}.grib2"
                    data_arr.append(data)
            
            codes_release(gid)
    return data_arr


def main():
    os.makedirs(PARQUET_DIR, exist_ok=True)
    for coords in tqdm(range(len(coords_list)), desc="Parsing GRIB files"):
        latlon = coords_list[coords].split(',')
        lat = float(latlon[0])
        lon = float(latlon[1])
        # only process newly downloaded files
        filenames = [filename for filename in os.listdir(GRIB_DIR) if 'new-' in filename]
        if not filenames:
            return
        results_list = []
        with ProcessPoolExecutor(max_workers=MAX_WORKERS_PROC) as executor:
            futures = [executor.submit(parse_grib_file, f'{GRIB_DIR}/{filename}', lat, lon) for filename in filenames]
            for future in as_completed(futures):
                res = future.result()
                results_list.append(res)
        # Flatten the list of lists
        flat_list = [item for sublist in results_list for item in sublist]
        # Create a DataFrame
        df = pd.DataFrame(flat_list)
        df.to_parquet(f'{PARQUET_DIR}/{int(time.time())}.parquet', index=False, engine="pyarrow")


if __name__ == "__main__":
    main()