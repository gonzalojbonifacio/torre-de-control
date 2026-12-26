param([int]$anio = 0)
# Compara el tablero de Power BI que está abierto con las mismas cuentas hechas en Python.
# Uso: abrir powerbi\TorreDeControl, tocar Actualizar y correr:  .\pruebas\comparar_powerbi.ps1
# Con la planilla de ejemplo cargada en el parámetro Archivo:    .\pruebas\comparar_powerbi.ps1 -anio 2013
$bin = "C:\Program Files\Microsoft Power BI Desktop\bin"
$motores = @(Get-CimInstance Win32_Process -Filter "Name='msmdsrv.exe'")
if ($motores.Count -ne 1) { "Tiene que haber un solo Power BI abierto (hay $($motores.Count))"; exit 2 }
$puerto = (Get-NetTCPConnection -OwningProcess $motores[0].ProcessId -State Listen | Select-Object -First 1).LocalPort
[void][Reflection.Assembly]::LoadFrom("$bin\Microsoft.PowerBI.AdomdClient.dll")
$c = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection "Data Source=localhost:$puerto"
$c.Open()
$k = $c.CreateCommand(); $k.CommandTimeout = 60
$k.CommandText = [IO.File]::ReadAllText("$PSScriptRoot\consultas_powerbi.dax")
$l = $k.ExecuteReader(); $todo = @()
do {
  $filas = @()
  while ($l.Read()) { $f = @(); for ($i = 0; $i -lt $l.FieldCount; $i++) { $f += , $l.GetValue($i) }; $filas += , $f }
  $todo += , $filas
} while ($l.NextResult())
$c.Close()
$salida = Join-Path $env:TEMP "torre_powerbi.json"
[IO.File]::WriteAllText($salida, (ConvertTo-Json -InputObject $todo -Depth 6 -Compress))
python "$PSScriptRoot\comparar_powerbi.py" $salida $anio
Remove-Item $salida
