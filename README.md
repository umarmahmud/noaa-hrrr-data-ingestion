## How to run the solution

1. Create a Python virtual environment.
    - Please try to use **Python 3.12** to ensure maximum reproducibility
    - Navigate to your project folder - `cd path/to/your/project`
    - Create the virtual environment - `python3 -m venv comity-venv`
    - Activate the virtual environment - `source comity-venv/bin/activate`


2. Install dependencies: `pip install -r requirements.txt`


3. Make scripts executable.
    - `chmod +x hrrr-ingest.sh`
    - `chmod +x tasks/*.py`


3. Run the script.
    - With defaults: `./hrrr-ingest.sh points.txt`
    - With options: `./hrrr-ingest.sh <latlon_file> [--run-date YYYY-MM-DD] [--variables var1,var2] [--num-hours N]`