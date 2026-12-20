// Send application identifiers and the full-screen state over the session bus.
let observed = null;
const windows = new Set();

function identity(window) {
    return window && window.normalWindow
        ? String(window.desktopFileName || window.resourceClass || "").slice(0, 100) : "";
}

function publish() {
    const app = identity(observed);
    const open = [...new Set([...windows].map(identity).filter(Boolean))];
    callDBus("io.github.akgn9manager.Context", "/Context",
             "io.github.akgn9manager.Context", "Update",
             app, Boolean(app && observed.fullScreen), JSON.stringify(open));
}

function add(window) {
    windows.add(window);
    window.desktopFileNameChanged.connect(publish);
    window.windowClassChanged.connect(publish);
}

function remove(window) {
    windows.delete(window);
    if (window === observed)
        follow(null);
    else
        publish();
}

function follow(window) {
    if (observed)
        observed.fullScreenChanged.disconnect(publish);
    observed = window;
    if (observed)
        observed.fullScreenChanged.connect(publish);
    publish();
}

for (const window of workspace.stackingOrder)
    add(window);
workspace.windowAdded.connect(window => {
    add(window);
    publish();
});
workspace.windowRemoved.connect(remove);
workspace.windowActivated.connect(follow);
follow(workspace.activeWindow);
