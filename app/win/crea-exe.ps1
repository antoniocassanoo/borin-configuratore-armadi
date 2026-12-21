# Costruisce "BORIN Configuratore armadi.exe" (un file solo) dai sorgenti dell'app.
# Uso:  & ".\app\win\crea-exe.ps1"  [-Dove <cartella>] [-SenzaCollegamento]   (di serie: il Desktop e il menu Start)
# Ambiente: %LOCALAPPDATA%\borin-configuratore-build\venv (numpy, Pillow, psd-tools, PyInstaller).
param([string]$Dove = [Environment]::GetFolderPath('Desktop'), [switch]$SenzaCollegamento)
$ErrorActionPreference = 'Stop'
$win = Split-Path -Parent $MyInvocation.MyCommand.Path
$app = Split-Path -Parent $win
$lavoro = Join-Path $env:LOCALAPPDATA 'borin-configuratore-build'
$venv = Join-Path $lavoro 'venv'
if (-not (Test-Path "$venv\Scripts\python.exe")) { & 'C:\Program Files\Python313\python.exe' -m venv $venv }
$py = "$venv\Scripts\python.exe"
& $py -m pip install --disable-pip-version-check -q pyinstaller numpy pillow
if ($LASTEXITCODE) { throw 'Installazione di PyInstaller non riuscita.' }

# pagina, logo, stile e dati aggiornati dai sorgenti del pannello
& $py -I "$app\monta.py"
if ($LASTEXITCODE) { throw 'monta.py non riuscito.' }

# icona dal logo BORIN del pannello
$ico = Join-Path $lavoro 'configuratore.ico'
& $py -I -c "from PIL import Image; Image.open(r'$app\web\img\icona@2x.png').convert('RGBA').save(r'$ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
if ($LASTEXITCODE) { throw 'Icona non creata.' }

$nome = 'BORIN Configuratore armadi'
$exe = Join-Path $Dove "$nome.exe"
if (Test-Path $exe) {
    try { [IO.File]::Open($exe, 'Open', 'ReadWrite', 'None').Close() }
    catch { throw "L'app e' aperta: chiudila e rilancia." }
}
$arg = @('--noconfirm', '--clean', '--log-level', 'WARN', '--onefile', '--windowed', '--name', $nome, '--icon', $ico,
    '--paths', $app, '--hidden-import', 'motore', '--hidden-import', 'tkinter.filedialog',
    '--exclude-module', 'psd_tools', '--exclude-module', 'scipy', '--exclude-module', 'matplotlib',
    '--add-data', "$app\web;web", '--add-data', "$app\dati;dati",
    '--distpath', $Dove, '--workpath', "$lavoro\build", '--specpath', $lavoro)
& "$venv\Scripts\pyinstaller.exe" @arg "$app\server.py"
if ($LASTEXITCODE) { throw "PyInstaller non e' riuscito a creare l'exe." }
# collegamento nel menu Start (non per le copie di prova e di pubblicazione)
if (-not $SenzaCollegamento) {
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) "$nome.lnk"))
$lnk.TargetPath = $exe; $lnk.WorkingDirectory = $Dove; $lnk.IconLocation = "$exe,0"; $lnk.Description = 'Configuratore armadi BORIN'; $lnk.Save()
}
"Fatto: $exe ({0:N0} MB)" -f ((Get-Item $exe).Length / 1MB)
