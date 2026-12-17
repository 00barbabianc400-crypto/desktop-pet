param([switch]$Offline)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (!(Test-Path $python)) {
        if ($Offline) { throw 'Ambiente .venv assente.' }
        python -m venv .venv
        if ($LASTEXITCODE) { throw 'Creazione .venv fallita.' }
    }
    function Invoke-Python {
        & $python @args
        if ($LASTEXITCODE) { throw "Comando Python fallito: $args" }
    }
    if (!$Offline) {
        Invoke-Python -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
    }
    Invoke-Python -m pip check
    Invoke-Python -c "from PIL import Image; from core.animation_engine import ginger; src=Image.open('animations/idle/sit_idle.webp'); frame=Image.frombytes('RGBA',(256,256),ginger(src.convert('RGBA').tobytes())); sprite=frame.crop(frame.getbbox()); side=max(sprite.size); tile=Image.new('RGBA',(side,side)); tile.paste(sprite,((side-sprite.width)//2,(side-sprite.height)//2)); tile.resize((256,256), Image.Resampling.LANCZOS).save('DesktopPet.ico', sizes=[(n,n) for n in (16,24,32,48,64,128,256)])"
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut((Join-Path $PSScriptRoot 'Desktop Pet.lnk'))
    $link.TargetPath = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
    $link.Arguments = '"' + (Join-Path $PSScriptRoot 'main.py') + '"'
    $link.WorkingDirectory = $PSScriptRoot
    $link.WindowStyle = 7
    $link.Description = 'Desktop Pet'
    $link.IconLocation = (Join-Path $PSScriptRoot 'DesktopPet.ico') + ',0'
    $link.Save()
    $signed = Start-Process -FilePath $link.TargetPath -ArgumentList 'main.py','--smoke-test' -WorkingDirectory $PSScriptRoot -PassThru -Wait
    if ($signed.ExitCode -ne 0) { throw "Avvio con Python firmato fallito: $($signed.ExitCode)" }
} finally {
    Pop-Location
}
