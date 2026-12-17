"""Il menu di sistema rimane raggiungibile anche con il click-through."""
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


class Tray(QSystemTrayIcon):
    def __init__(self, icon, command):
        super().__init__(icon)
        self.menu = QMenu()
        self.menu.setStyleSheet("""
            QMenu { background: white; color: #182338; border: 1px solid #e2e8f0;
                    padding: 6px; font: 10pt "Segoe UI"; }
            QMenu::item { padding: 7px 22px; border-radius: 7px; }
            QMenu::item:selected { background: #eaf2ff; color: #184fba; }
            QMenu::separator { height: 1px; background: #e6eaf1; margin: 5px; }
        """)
        self.actions_by_key = {}
        for key, title in (("pet", "Accarezza"), ("play", "Giochiamo"), ("recall", "Vieni qui"),
                           ("hide", "Nascondi"), ("pause", "Pausa"), ("focus", "Concentrazione"),
                           ("settings", "Impostazioni…"), ("restart", "Riavvia il gatto"), ("exit", "Esci")):
            if key in ("hide", "settings", "exit"):
                self.menu.addSeparator()
            action = self.menu.addAction(title)
            action.triggered.connect(lambda checked=False, k=key: command(k))
            self.actions_by_key[key] = action
        self.actions_by_key["focus"].setCheckable(True)
        self.setContextMenu(self.menu)
        self.activated.connect(lambda why: command("settings") if why == self.ActivationReason.DoubleClick else None)
        self.show()

    def sync(self, cfg, hidden, paused):
        self.setToolTip(f"{cfg['name']} · Desktop Pet")
        actions = self.actions_by_key
        actions["hide"].setText("Mostra il gatto" if hidden else "Nascondi il gatto")
        actions["pause"].setText("Riprendi" if paused else "Metti in pausa")
        actions["focus"].setChecked(cfg["focus"])
        actions["play"].setEnabled(not (hidden or paused or cfg["focus"]))
        actions["pet"].setEnabled(not (hidden or paused))

    def popup(self):
        self.menu.popup(QCursor.pos())
