# Gera o MDMS portátil para Windows (pasta/zip com Python embutido, sem instalar nada para o usuário final).
# Rode no Windows (PowerShell 5.1+), com um Python 3.x e acesso à internet:
#     powershell -ExecutionPolicy Bypass -File windows\build_portable.ps1
param(
    [string]$PyVer = '3.12.8',            # versão do Python embutido (precisa ter wheels de Pillow/numpy)
    [string]$Out   = 'dist-windows'
)
$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
$dist = Join-Path $root $Out
$pkg  = Join-Path $dist 'MDMS'
$py   = Join-Path $pkg 'python'
if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
New-Item -ItemType Directory -Force $py | Out-Null

Write-Host "==> Baixando Python $PyVer (embeddable, 64 bits)"
$zip = Join-Path $dist 'pyembed.zip'
Invoke-WebRequest "https://www.python.org/ftp/python/$PyVer/python-$PyVer-embed-amd64.zip" -OutFile $zip
Expand-Archive $zip -DestinationPath $py -Force
Remove-Item $zip

# configura os caminhos de importação do Python embutido
$short = ($PyVer.Split('.')[0..1] -join '')              # 3.12.8 -> 312
$pth = Join-Path $py "python$short._pth"
@("python$short.zip", '.', '..\app', 'Lib\site-packages', 'import site') | Set-Content -Encoding ASCII $pth

Write-Host "==> Instalando Pillow e numpy (wheels para Windows 64 bits)"
$site = Join-Path $py 'Lib\site-packages'
$pyver2 = ($PyVer.Split('.')[0..1] -join '.')
python -m pip install --upgrade pip | Out-Null
python -m pip install --target $site --only-binary=:all: --platform win_amd64 --python-version $pyver2 --implementation cp pillow numpy
if ($LASTEXITCODE -ne 0) { throw 'pip falhou' }

Write-Host "==> Copiando o aplicativo"
$app = Join-Path $pkg 'app'
New-Item -ItemType Directory -Force $app | Out-Null
Copy-Item -Recurse (Join-Path $root 'app\mdms') $app
Get-ChildItem $app -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force
Copy-Item (Join-Path $PSScriptRoot 'MDMS.bat'), (Join-Path $PSScriptRoot 'MDMS-console.bat'), (Join-Path $PSScriptRoot 'mdms-cli.bat'), (Join-Path $PSScriptRoot 'LEIA-ME-WINDOWS.txt') $pkg
Copy-Item (Join-Path $root 'LICENSE') $pkg

Write-Host "==> Teste rápido (gera uma ROM de verificação)"
$t = Join-Path $dist 'teste'; New-Item -ItemType Directory -Force $t | Out-Null
$bytes = New-Object byte[] 524288
[System.Text.Encoding]::ASCII.GetBytes('SEGA MEGA DRIVE ').CopyTo($bytes, 0x100)
[IO.File]::WriteAllBytes((Join-Path $t 'a.bin'), $bytes)
& (Join-Path $pkg 'mdms-cli.bat') -o (Join-Path $t 'saida.bin') (Join-Path $t 'a.bin') (Join-Path $t 'a.bin')
if (-not (Test-Path (Join-Path $t 'saida.bin'))) { throw 'o teste de geração de ROM falhou' }
Remove-Item -Recurse -Force $t

$zipOut = Join-Path $dist 'MDMS-windows-x64.zip'
Compress-Archive -Path $pkg -DestinationPath $zipOut
Write-Host "Pronto: $zipOut"
