import os
import glob
import sys
import duckdb
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

GRIB_DIR = f'{os.getcwd()}/grib_files'
PARQUET_DIR = f'{os.getcwd()}/parquet_files'
DUCKDB_DIR = f'{os.getcwd()}/db'

def merge_parquet_files(parquet_dir):
    """Reads and merges all Parquet files in a directory."""
    files = glob.glob(os.path.join(parquet_dir, "*.parquet"))
    if not files:
        raise FileNotFoundError(f"No .parquet files found in: {parquet_dir}")
    
    print(f"Found {len(files)} parquet files.")
    dfs = [pd.read_parquet(f) for f in files]
    merged_df = pd.concat(dfs, ignore_index=True)
    print(f"Merged DataFrame shape before deduplication: {merged_df.shape}")
    return merged_df


def insert_into_duckdb(df, db_path, table_name="grib_data"):
    """Inserts deduplicated rows into DuckDB table, avoiding duplicates."""
    """for lat/lon clustered together, we might have duplicate entries"""
    df = df.drop_duplicates()
    print(f"DataFrame shape after deduplication: {df.shape}")

    con = duckdb.connect(db_path)

    # Create table if it doesn't exist (schema inferred from DataFrame)
    con.execute(f"""
        CREATE TABLE IF NOT EXISTS {table_name} AS
        SELECT * FROM df LIMIT 0
    """)

    # Insert only rows that don't already exist in the table
    con.execute(f"""
        INSERT INTO {table_name}
        SELECT * FROM df
        EXCEPT
        SELECT * FROM {table_name}
    """)

    con.close()
    print("✅ Unique data inserted into DuckDB.")


def post_processing():
    # clear parquet directory
    for filename in os.listdir(PARQUET_DIR):
        file_path = os.path.join(PARQUET_DIR, filename)
        if os.path.isfile(file_path):
            os.remove(file_path)

    # rename grib files once processed since they are no longer 'new'
    for filename in os.listdir(GRIB_DIR):
        if 'new-' in filename:
            os.rename(f'{GRIB_DIR}/{filename}', f'{GRIB_DIR}/{filename}'.replace('new-', ''))


def main():
    if not os.listdir(PARQUET_DIR):
        print("No new files to process")
        return
    try:
        os.makedirs(DUCKDB_DIR, exist_ok=True)
        df = merge_parquet_files(PARQUET_DIR)
        insert_into_duckdb(df, f'{DUCKDB_DIR}/data.db')
        post_processing()
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
