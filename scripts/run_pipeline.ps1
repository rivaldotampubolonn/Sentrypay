# Run the intelligence data pipeline and show produced artifacts
# Usage: Open PowerShell as admin and run from repo root or run this script directly.
$composeFile = "docker-compose.yml"
Write-Host "Running intelligence data pipeline (container)..."
docker compose -f $composeFile run --rm intelligence-service python -m app.ml.data_pipeline

Write-Host "Listing /models/processed inside container (if present):"
docker compose -f $composeFile run --rm intelligence-service sh -c 'ls -la /models/processed || echo "/models/processed not found"'

Write-Host "If the above created files, consider copying them from the container or mounting /models to host in docker-compose.yml."