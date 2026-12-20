const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const directory = path.join(__dirname, "..", "browser");
const event = () => ({addListener(handler) { this.emit = handler; }});
const messages = [];
let disconnects = 0;
let tabs = [];
let alarm;
const chrome = {
    tabs: {query: async query => { assert.equal(query.audible, true); return tabs; },
        onUpdated: event(), onRemoved: event()},
    alarms: {onAlarm: event(), get: async () => alarm,
        create: async () => { alarm = true; }, clear: async () => { alarm = false; }},
    runtime: {getURL: file => path.join(directory, file), onStartup: event(), onInstalled: event(),
        connectNative: name => {
            assert.equal(name, "io.github.akgn9manager.streaming");
            return {onDisconnect: event(), postMessage: message => messages.push(JSON.stringify(message)),
                disconnect: () => { disconnects++; }};
        }},
};
const context = vm.createContext({chrome, URL, fetch: async file => ({
    json: async () => JSON.parse(fs.readFileSync(file, "utf8")),
})});
vm.runInContext(fs.readFileSync(path.join(directory, "worker.js"), "utf8"), context);
const flush = () => vm.runInContext("pending", context);

(async () => {
    tabs = [
        {url: "https://www.netflix.com/watch/private"},
        {url: "https://open.spotify.com/track/private", incognito: true},
        {url: "https://www.youtube.com/watch?v=private", mutedInfo: {muted: true}},
        {url: "https://www.netflix.com.other.example/"},
    ];
    chrome.tabs.onUpdated.emit(1, {audible: true});
    await flush();
    assert.deepEqual(messages, ['{"playing":["netflix"]}']);
    chrome.alarms.onAlarm.emit({name: "renew-local-audio-context"});
    await flush();
    assert.equal(messages.length, 2);
    tabs = [];
    chrome.tabs.onRemoved.emit(1);
    await flush();
    assert.equal(disconnects, 1);
    assert.equal(alarm, false);
})().catch(error => { console.error(error); process.exitCode = 1; });
