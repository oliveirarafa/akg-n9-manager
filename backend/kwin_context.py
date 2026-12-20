"""Optional focus observation using KWin's session scripting interface."""

import json
from pathlib import Path
import re

INTERFACE = "io.github.akgn9manager.Context"
KWIN = "org.kde.KWin"
SCRIPT = "io.github.akgn9manager.context"
XML = f"""<node><interface name="{INTERFACE}">
<method name="Update"><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>"""


def app_id(app):
    if not isinstance(app, str) or not re.fullmatch(r"[\w. +:-]{1,100}", app):
        return ""
    return app.strip().casefold().removesuffix(".desktop")


def window_signals(app, fullscreen, opened=()):
    signals = {("open", identifier) for entry in opened if (identifier := app_id(entry))}
    if identifier := app_id(app):
        signals.add(("focus", identifier))
        if fullscreen:
            signals.add(("fullscreen", identifier))
    return signals


class Observer:
    def __init__(self):
        from gi.repository import Gio, GLib

        self.gio, self.glib = Gio, GLib
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        except GLib.Error as error:
            raise RuntimeError("D-Bus de sessão indisponível") from error
        self.app = None
        self.owner = None
        self.fullscreen = False
        self.opened = []
        self.script_id = None
        node = Gio.DBusNodeInfo.new_for_xml(XML)
        self.registration = self.bus.register_object("/Context", node.interfaces[0], self.update, None, None)
        try:
            result = self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                               "RequestName", "(su)", (INTERFACE, 4))
            if result[0] != 1:
                raise RuntimeError("Nome D-Bus de contexto já está em uso")
        except (GLib.Error, RuntimeError) as error:
            self.bus.unregister_object(self.registration)
            raise RuntimeError("Não foi possível registrar o observador KWin") from error

    def call(self, destination, path, interface, method, signature=None, values=()):
        params = self.glib.Variant(signature, values) if signature else None
        return self.bus.call_sync(destination, path, interface, method, params, None,
                                  self.gio.DBusCallFlags.NO_AUTO_START, 500, None).unpack()

    def update(self, connection, sender, path, interface, method, parameters, invocation):
        if sender != self.owner:
            invocation.return_dbus_error(INTERFACE + ".AccessDenied", "Somente KWin pode publicar contexto")
            return
        app, fullscreen, encoded = parameters.unpack()
        try:
            opened = json.loads(encoded) if len(encoded) < 131072 else None
            if not isinstance(opened, list) or any(not isinstance(item, str) for item in opened):
                raise ValueError("Lista de janelas inválida")
        except ValueError:
            self.app = None
            invocation.return_dbus_error(INTERFACE + ".InvalidSnapshot", "Estado de janelas inválido")
            return
        self.app, self.fullscreen, self.opened = app, fullscreen, opened
        invocation.return_value(None)

    def scripting(self, method, signature, values):
        return self.call(self.owner, "/Scripting", "org.kde.kwin.Scripting", method, signature, values)

    def sample(self, check_script=False):
        try:
            if check_script:
                owner, = self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                   "GetNameOwner", "(s)", (KWIN,))
                if owner != self.owner:
                    self.owner, self.script_id, self.app = owner, None, None
                loaded, = self.scripting("isScriptLoaded", "(s)", (SCRIPT,))
                if self.script_id is None or not loaded:
                    self.app = None
                    if loaded:
                        self.scripting("unloadScript", "(s)", (SCRIPT,))
                    path = str(Path(__file__).with_name("kwin-context.js").resolve())
                    self.script_id, = self.scripting("loadScript", "(ss)", (path, SCRIPT))
                    if self.script_id < 0:
                        self.script_id = None
                        return set(), False
                    self.call(owner, f"/Scripting/Script{self.script_id}", "org.kde.kwin.Script", "run")
        except self.glib.Error:
            self.app, self.script_id = None, None
            return set(), False
        context = self.glib.MainContext.default()
        for _ in range(64):
            if not context.iteration(False):
                break
        return (window_signals(self.app, self.fullscreen, self.opened), True) if self.app is not None else (set(), False)

    def close(self):
        try:
            if self.owner is not None and self.script_id is not None:
                self.scripting("unloadScript", "(s)", (SCRIPT,))
        except self.glib.Error:
            pass
        self.bus.unregister_object(self.registration)
        try:
            self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                      "ReleaseName", "(s)", (INTERFACE,))
        except self.glib.Error:
            pass
