$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$pythonw = Join-Path $root '.venv\Scripts\pythonw.exe'

function Confirm([string]$message) {
    $answer = (New-Object -ComObject WScript.Shell).Popup($message, 0, 'Desktop Pet', 36)
    return $answer -eq 6
}

function Notice([string]$message) {
    (New-Object -ComObject WScript.Shell).Popup($message, 0, 'Desktop Pet', 48) | Out-Null
}

function Find-Python {
    foreach ($path in @(
        "$env:LocalAppData\Programs\Python\Python314\python.exe",
        "$env:ProgramFiles\Python314\python.exe")) {
        if (Test-Path -LiteralPath $path) { return $path }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $found = & py -3.14 -c "import sys; print(sys.executable)"
        if ($LASTEXITCODE -eq 0 -and $found) { return $found.Trim() }
    }
    return $null
}

try {
    if (!(Test-Path -LiteralPath $pythonw)) {
        $base = Find-Python
        if (-not $base) {
            if (!(Get-Command winget -ErrorAction SilentlyContinue)) {
                throw 'Python 3.14 non è installato e winget non è disponibile.'
            }
            $accepted = Confirm "Python 3.14 non è presente.`n`nVerrà installato solo per l'utente corrente, tramite winget. Windows può chiedere un'ulteriore conferma.`n`nContinuare?"
            if (-not $accepted) { return }
            & winget install -e --id Python.Python.3.14 --scope user --accept-package-agreements --accept-source-agreements
            $base = Find-Python
            if (-not $base) { throw 'Python 3.14 non risulta installato.' }
        }
        & $base -c "import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 14) else 1)"
        if ($LASTEXITCODE) { throw 'Serve Python 3.14 o successivo.' }
        $accepted = Confirm "Creo la cartella .venv in questa directory.`n`nNon modifica le altre installazioni di Python.`n`nContinuare?"
        if (-not $accepted) { return }
        & $base -m venv (Join-Path $root '.venv')
        if ($LASTEXITCODE) { throw 'Creazione dell''ambiente non riuscita.' }
        $accepted = Confirm "Scarico da PyPI soltanto i componenti indicati in requirements.txt:`n`n- PySide6 Essentials 6.12.1`n- Pillow 13.0.0`n`nServono per disegnare il gatto. Nessun altro programma viene aggiornato.`n`nContinuare?"
        if (-not $accepted) { return }
        $python = Join-Path $root '.venv\Scripts\python.exe'
        & $python -m pip install --disable-pip-version-check --only-binary=:all: -r (Join-Path $root 'requirements.txt')
        if ($LASTEXITCODE) { throw 'Installazione dei componenti non riuscita.' }
        & $python -c "import PySide6, PIL"
        if ($LASTEXITCODE) { throw 'I componenti installati non si avviano.' }
        Notice "Componenti installati. Il gatto si avvia. All'avvio controllerà se su GitHub è disponibile una versione più recente."
    }
    Start-Process -FilePath $pythonw -ArgumentList "`"$root\main.py`"" -WorkingDirectory $root
} catch {
    Notice $_.Exception.Message
}
