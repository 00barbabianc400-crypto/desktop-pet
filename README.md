# Desktop Pet · Windows 11 x64

Apri **Desktop Pet.lnk** con un doppio clic. Il collegamento avvia `pythonw.exe`, già firmato dalla Python Software Foundation: il controllo delle applicazioni di Windows accetta quel programma e non viene disattivato. Il 17 dicembre 2026 lo smoke test è terminato con codice 0, a 24 FPS. L'EXE non firmato è stato rimosso da questa cartella: il criterio di Windows lo bloccava e il pacchetto includeva librerie di rete non usate dal gatto. `.\build.ps1` può ricrearlo.

Il gatto compare sulla barra delle applicazioni; non si apre una console. Nell'area di notifica (anche sotto **Mostra icone nascoste**) fai doppio clic sul gatto per le impostazioni, clic destro per il menu. Scegli **Esci** per terminare il processo. Chiudere il pannello non chiude il gatto.

- Clic per salutarlo, passaggi avanti e indietro per accarezzarlo. Tieni premuto per 350 ms oppure trascina; al rilascio cerca il primo appoggio.
- **Vieni qui** lo richiama dal menu. **Riavvia il gatto** lo riposiziona sul monitor principale. La modalità click-through lascia disponibile il menu nella tray.
- Per provare le finestre lascia visibile un bordo superiore con spazio per il gatto. Le pareti devono essere libere e raggiungibili. Le azioni spontanee non sono garantite a ogni passaggio.
- L'audio e l'avvio con Windows sono inizialmente spenti. L'avvio automatico registra il `pythonw.exe` firmato e `main.py`. Se sposti il progetto, disattivalo e riattivalo. La scelta modifica solo il valore `DesktopPet` in `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- Preferenze: `%APPDATA%\DesktopPet\settings.json`. Log rotanti: `pet.log` nella stessa cartella. Per ripristinare i valori iniziali, disattiva l'avvio automatico, esci e rinomina il JSON.

## Installazione
Su un altro PC Windows 11 a 64 bit, con Python 3.14, non copiare `.venv`. Dalla cartella del progetto:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Il doppio clic su **Desktop Pet.lnk** avvia il gatto. Se l'ambiente manca, `avvia.ps1` chiede conferma prima di installare Python 3.14, creare `.venv` e scaricare PySide6 e Pillow. All'avvio, anche da Windows, il programma controlla `config\release.json`: scrivi il repository nel formato `proprietario/desktop-pet` prima del push. Con una release GitHub più recente chiede conferma e sostituisce solo i file del programma.

Il file richiede solo PySide6 Essentials 6.12.1 e Pillow 13.0.0. `shiboken6` arriva insieme a PySide6. Lint, test e PyInstaller non vengono scaricati. L'avvio del gatto non aggiorna questi pacchetti. `.\build.ps1` crea l'ambiente, installa quelle due librerie e ricrea il collegamento.

## Materiale e architettura
Il gatto usa `manifest.json` e `animations/`. Anteprima, tabella di verifica, tavola e generatore del modello non servono all'avvio e sono stati tolti dalla cartella.

`main.py` coordina i timer Qt. `core/` contiene orologio WebP, cache, fisica, sequenze comportamentali, profili, audio e preferenze. `windows/` incapsula HWND, DWM, monitor e timer di inattività. `ui/` contiene pannello e menu condiviso tra tray e personaggio.

## Rapporto tecnico — 17 dicembre 2026

- Asset: 49 WebP 256×256, 2.026 fotogrammi, 20 cicli e 29 azioni singole. Tempi, alpha, ancore e impronte verificati. Un PNG statico di riferimento. Tutti i WebP incorporati coincidono con `verifica.csv`. In caso di mancanze: corsa → passo, sonno → accucciato, presa → caduta, graffi laterali → frontale, poi idle o prima posa disponibile. L'orientamento della testa usa le pose fornite. Nessun audio originale disponibile: miagolio e fusa sintetici.
- Windows 11 x64, Python 3.14.3: 82 test superati, copertura 89%. Ruff e `pip check` superati. Avvio da sorgenti verificato. Prova breve prima dell'ottimizzazione della cache: 23 FPS nel campione finale, 108,1 MiB di memoria, 0,156 s CPU in circa 6 s. Non è una misura di regime dell'EXE.
- Overlay e dimensioni verificati su due monitor fisici al 100% e al 150%. Prove automatizzate di trasparenza, comportamento e superfici. Trascinamento, registro e uscita audio simulati. Da collaudare manualmente queste interazioni, lo schermo intero e l'uso prolungato. Il controllo dei tipi con mypy è stato bloccato da Windows.
- `dist\DesktopPet.exe`: 70.617.303 byte, SHA-256 `0e50760a2a3928963f667b713f901d3802559def993b49742073803b9518ee3e`. L'impronta identifica questa build, non quelle successive.
- 25 pacchetti della `.venv`, incluse le dipendenze indirette. 7.066 file coerenti con i registri locali; 6.990 confrontati anche con i wheel verificati tramite SHA-256 PyPI. I 76 file aggiuntivi sono 43 launcher e 33 metadati di pip. Esclusi dai confronti 2.994 file bytecode e 25 registri senza hash. Nessuna differenza nei 69 binari nativi inclusi rispetto agli input della build.
- Le firme Authenticode di `python.exe` e `python314.dll` di origine risultano valide. Il pacchetto include componenti di Pillow, PySide6 Essentials, shiboken6 e il caricatore PyInstaller. Gli strumenti di test e mypy non sono richiesti per l'esecuzione. Il controllo di integrità non è una certificazione antimalware né un controllo degli avvisi CVE. Le dipendenze indirette e gli hash non sono bloccati in `requirements.txt`: per riprodurre la distribuzione conservare l'inventario e ripetere la verifica a ogni build.
