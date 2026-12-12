# One-command local startup (for environments without Docker)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Starting AI Tech Consultant Platform locally..." -ForegroundColor Cyan

$p1 = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8001" -WorkingDirectory "$Root\task1-knowledge-brain" -PassThru
$p2 = Start-Process -FilePath "npm" -ArgumentList "start" -WorkingDirectory "$Root\task2-inbox-agent" -PassThru
$p3 = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --host 0.0.0.0 --port 8003" -WorkingDirectory "$Root\task3-meeting-to-scope" -PassThru
$p4 = Start-Process -FilePath "npm" -ArgumentList "start" -WorkingDirectory "$Root\frontend" -PassThru

Write-Host "Services started:" -ForegroundColor Green
Write-Host "  Frontend:          http://localhost:3000"
Write-Host "  Task 1 Knowledge:  http://localhost:8001/docs"
Write-Host "  Task 2 Inbox:      http://localhost:8002/health"
Write-Host "  Task 3 Meetings:   http://localhost:8003/docs"
Write-Host "Press Enter to stop all services..."
Read-Host

Stop-Process -Id $p1.Id, $p2.Id, $p3.Id, $p4.Id -ErrorAction SilentlyContinue
