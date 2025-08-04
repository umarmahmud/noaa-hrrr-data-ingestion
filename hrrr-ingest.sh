#!/bin/bash

ALLOWED=("surface_pressure" "surface_roughness" "visible_beam_downward_solar_flux" "visible_diffuse_downward_solar_flux" "temperature_2m" "dewpoint_2m" "relative_humidity_2m" "u_component_wind_10m" "u_component_wind_80m" "v_component_wind_10m" "v_component_wind_80m")

LATLON_FILE="$1"
shift

# Default values
INPUT_DATE=$(date +"%Y-%m-%d")
IFS=',' VARIABLES="${ALLOWED[*]}"
NUM_HOURS=48

# Validate lat/lon file
if [[ -z "$LATLON_FILE" ]]; then
    echo "Usage: $0 <latlon_file> [--run-date YYY-YMM-DD] [--variables var1,var2] [--num-hours N]"
    exit 1
fi

# Parse command-line arguments
while [[ "$#" -gt 0 ]]; do
    case "$1" in
        --run-date) INPUT_DATE="$2"; shift 2 ;;
        --variables) VARIABLES=$(echo "$2" | tr '[:upper:]' '[:lower:]'); shift 2 ;;
        --num-hours) NUM_HOURS="$2"; shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 1 ;;
    esac
done

# convert lat/lon from input file to a YAML-compatible array
COORDS="["
while IFS= read -r line || [ -n "$line" ]; do
  COORDS+="\"$line\","
done < "$LATLON_FILE"
# Remove the trailing comma and close the array
COORDS="${COORDS%,}]"

# === Validate DATE ===
if command -v gdate >/dev/null 2>&1; then
  DATE_CMD="gdate"
else
  DATE_CMD="date"
fi

if ! [[ "$INPUT_DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
    echo "❌ Invalid date format: '$INPUT_DATE'. Expected: YYYY-MM-DD"
    exit 1
fi

# Try conversion
if ! CONVERTED_DATE=$($DATE_CMD -d "$INPUT_DATE" +"%Y%m%d" 2>/dev/null); then
    echo "❌ Invalid date value: '$INPUT_DATE' (failed to parse)"
    exit 1
fi

# Get today's date in same format
TODAY=$($DATE_CMD +"%Y%m%d")

# Check if input date is in the future
if (( CONVERTED_DATE > TODAY )); then
    echo "❌ Date cannot be in the future: $INPUT_DATE"
    exit 1
fi

# === Validate NUM_HOURS ===
if ! [[ "$NUM_HOURS" =~ ^[0-9]+$ ]]; then
  echo "❌ num-hours must be a positive integer."
  exit 1
fi

if (( NUM_HOURS < 1 || NUM_HOURS > 48 )); then
  echo "❌ num-hours must be between 1 and 48 (inclusive). Got: $NUM_HOURS"
  exit 1
fi

# Parse variables into array
IFS=',' read -ra VAR_ARRAY <<< "$VARIABLES"

# Function to check if a value is in the allowed list
is_allowed() {
  local val="$1"
  for allowed in "${ALLOWED[@]}"; do
    [[ "$val" == "$allowed" ]] && return 0
  done
  return 1
}

for var in "${VAR_ARRAY[@]}"; do
  if ! is_allowed "$var"; then
    echo "❌ Invalid variable: '$var'"
    echo "Allowed variables: ${ALLOWED[*]}"
    exit 1
  fi
done

VARIABLES=$(IFS=','; echo "${VAR_ARRAY[*]}")

# arguments: CONVERTED_DATE, VARIABLES, NUM_HOURS, COORDS

python3 tasks/download.py --run-date "$CONVERTED_DATE" --num-hours "$NUM_HOURS"
python3 tasks/parse.py --run-date "$CONVERTED_DATE"  --variables "$VARIABLES" --num-hours "$NUM_HOURS" --coordinates "$COORDS"
python3 tasks/merge.py