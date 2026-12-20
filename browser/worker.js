const services = fetch(chrome.runtime.getURL("services.json")).then(response => response.json());
const alarm = "renew-local-audio-context";
let port;
let previous;
let pending = Promise.resolve();

async function publish() {
    const allowed = await services;
    const tabs = await chrome.tabs.query({audible: true});
    const active = new Set();
    for (const tab of tabs) {
        if (!tab.url || tab.incognito || tab.mutedInfo?.muted)
            continue;
        const url = new URL(tab.url);
        if (url.protocol === "https:" && Object.hasOwn(allowed, url.hostname))
            active.add(allowed[url.hostname]);
    }
    const snapshot = [...active].sort();
    if (!snapshot.length) {
        port?.disconnect();
        port = undefined;
        previous = undefined;
        await chrome.alarms.clear(alarm);
        return;
    }
    if (!port) {
        const connected = chrome.runtime.connectNative("io.github.akgn9manager.streaming");
        connected.onDisconnect.addListener(() => {
            if (port === connected) {
                port = undefined;
                previous = undefined;
            }
        });
        port = connected;
    }
    const fingerprint = JSON.stringify(snapshot);
    if (previous !== fingerprint) {
        port.postMessage({playing: snapshot});
        previous = fingerprint;
    }
    if (!(await chrome.alarms.get(alarm)))
        await chrome.alarms.create(alarm, {periodInMinutes: 0.5});
}

function refresh(renew = false) {
    pending = pending.then(async () => {
        if (renew)
            previous = undefined;
        await publish();
    }).catch(() => { previous = undefined; });
}

chrome.tabs.onUpdated.addListener((_id, change) => {
    if ("audible" in change || "mutedInfo" in change || "url" in change || change.status === "loading")
        refresh();
});
chrome.tabs.onRemoved.addListener(() => refresh());
chrome.alarms.onAlarm.addListener(event => { if (event.name === alarm) refresh(true); });
chrome.runtime.onStartup.addListener(() => refresh());
chrome.runtime.onInstalled.addListener(() => refresh());
