"""Quick test of route calculator with API key."""

import yaml
from core.route_calculator import RouteCalculator

# Load config
with open("config.yaml", "r") as f:
    config = yaml.safe_load(f)

api_key = config.get('route_planning', {}).get('openrouteservice_api_key', '')
home_base = config.get('route_planning', {}).get('home_base', '')

print(f"Home base: {home_base}")
print(f"API key present: {'Yes' if api_key else 'No'}")
print("-" * 50)

# Create calculator
calc = RouteCalculator(api_key)

# Clear any cached results from previous runs
calc.clear_cache()
print("Cache cleared")

# Test routes - using full addresses with SC
test_routes = [
    ("2110 Pickens St, Columbia, SC 29201", "100 Main St, Lexington, SC 29072"),
    ("2110 Pickens St, Columbia, SC 29201", "200 Richland Ave, Aiken, SC 29801"),
    ("100 Main St, Lexington, SC 29072", "500 Knox Abbott Dr, Cayce, SC 29033"),
]

for origin, dest in test_routes:
    print(f"\nRoute: {origin}")
    print(f"    -> {dest}")
    
    result = calc.get_drive_time(origin, dest)
    
    if result['success']:
        print(f"    ✓ {result['duration_minutes']} min, {result['distance_miles']} miles")
        print(f"    Source: {result['source']}")
    else:
        print(f"    ✗ Error: {result['error']}")

print("\n" + "=" * 50)
print("Test complete!")
