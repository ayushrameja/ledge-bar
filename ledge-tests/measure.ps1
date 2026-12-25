<# How light is an app while it sits idle? Start it first, then:
     .\measure.ps1 Ledge, LedgeGuard
     .\measure.ps1 yasb -Csv yasb.csv
   Waits for the app to settle, then takes a sample every 5 seconds. Name every process that belongs to the app: their figures are added up. #>
param([Parameter(Mandatory)][string[]]$Name, [int]$Settle = 90, [int]$Seconds = 90, [string]$Csv)
$ids = @(Get-Process $Name -ErrorAction SilentlyContinue).Id; if (-not $ids) { throw "Not running: $($Name -join ', ')" }
"Settling for $Settle seconds, then measuring for $Seconds. Leave the PC alone meanwhile."; Start-Sleep $Settle
$sum = { param($rows, $what) [double](($rows | Measure-Object $what -Sum).Sum) }; $before = $null; $end = (Get-Date).AddSeconds($Seconds + 3)
$samples = while ((Get-Date) -lt $end) {
    $p = @(Get-CimInstance Win32_PerfRawData_PerfProc_Process -Property IDProcess, WorkingSetPrivate, PrivateBytes, WorkingSet, PercentProcessorTime, Timestamp_Sys100NS | Where-Object { $_.IDProcess -in $ids })
    if (-not $p) { throw 'The app has closed.' }
    $now = [pscustomobject]@{ time = [double]$p[0].Timestamp_Sys100NS; busy = & $sum $p PercentProcessorTime }
    if ($before) { [pscustomobject]@{ TaskManagerMB = (& $sum $p WorkingSetPrivate) / 1MB; PrivateMB = (& $sum $p PrivateBytes) / 1MB; WithSharedMB = (& $sum $p WorkingSet) / 1MB; CorePercent = 100 * ($now.busy - $before.busy) / ($now.time - $before.time) } }
    $before = $now; Start-Sleep 5
}
if ($Csv) { $samples | Export-Csv $Csv }
$middle = { param($what) $v = @($samples.$what | Sort-Object); $v[[int][math]::Floor(($v.Count - 1) / 2)] }
"Memory in Task Manager    {0:0.0} MB`nPrivate memory in total   {1:0.0} MB`nWith shared Windows files {2:0.0} MB`nProcessor                 {3:0.00}% of one core`n{4} samples" -f (& $middle TaskManagerMB), (& $middle PrivateMB), (& $middle WithSharedMB), ($samples | Measure-Object CorePercent -Average).Average, @($samples).Count
