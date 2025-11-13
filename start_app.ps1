# Start the Self-Healing K8s Monitor Flask app
Write-Host "Starting Self-Healing Kubernetes Monitor..." -ForegroundColor Cyan
Write-Host "Access the dashboard at: http://localhost:5000" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host ""

cd $PSScriptRoot
$env:PYTHONPATH = "."
python -c "import sys; sys.path.insert(0, '.'); from src.main import app; app.run(host='0.0.0.0', port=5000, debug=True)"

