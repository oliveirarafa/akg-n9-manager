// Publish only the identity of the focused application and its full-screen state.
let observed = null;
function publish() {
    const window = observed;
    const app = window && window.normalWindow
        ? String(window.desktopFileName || window.resourceClass || "") : "";
    callDBus("io.github.akgn9manager.Context", "/Context",
             "io.github.akgn9manager.Context", "Update",
             app.slice(0, 100), Boolean(app && window.fullScreen));
}
function follow(window) {
    if (observed) {
        observed.fullScreenChanged.disconnect(publish);
        observed.desktopFileNameChanged.disconnect(publish);
    }
    observed = window;
    if (observed) {
        observed.fullScreenChanged.connect(publish);
        observed.desktopFileNameChanged.connect(publish);
    }
    publish();
}
workspace.windowActivated.connect(follow);
follow(workspace.activeWindow);
