"use strict";

const { contextBridge } = require("electron");

// Jen neškodné informace pro případné rozlišení web/desktop v UI.
contextBridge.exposeInMainWorld("desktopApp", {
  platform: process.platform,
  versions: {
    electron: process.versions.electron,
    chrome: process.versions.chrome,
  },
});
