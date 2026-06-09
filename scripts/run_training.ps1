# Run model training inside the intelligence container
# Usage: from repository root run PowerShell: .\scripts\run_training.ps1
$composeFile = "docker-compose.yml"
Write-Host "Running model training (this may take several minutes)..."
docker compose -f $composeFile run --rm intelligence-service python -m app.ml.train_model

Write-Host "Listing models directory inside container (if present):"
docker compose -f $composeFile run --rm intelligence-service sh -c 'ls -la /models/processed || echo "/models/processed not found"'