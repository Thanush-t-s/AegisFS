'use strict';
const { contextBridge, ipcRenderer } = require('electron');
const invoke = name => (...args) => ipcRenderer.invoke(`aegis:${name}`, ...args);
contextBridge.exposeInMainWorld('aegisFS', Object.freeze({
  getHealth:invoke('getHealth'), getStatus:invoke('getStatus'), getCapabilities:invoke('getCapabilities'),
  getMonitoringStatus:invoke('getMonitoringStatus'), startMonitoring:invoke('startMonitoring'), stopMonitoring:invoke('stopMonitoring'),
  getEvents:invoke('getEvents'), getLatestAssessment:invoke('getLatestAssessment'), getDetectionHistory:invoke('getDetectionHistory'),
  getIncidents:invoke('getIncidents'), getIncidentDetails:invoke('getIncidentDetails'), getIncidentReport:invoke('getIncidentReport'),
  getMLStatus:invoke('getMLStatus'), getBenchmarks:invoke('getBenchmarks'),
  subscribeToTelemetry(callback) {
    if (typeof callback !== 'function') throw new TypeError('Callback required');
    const listener = (_event, value) => callback(value);
    ipcRenderer.on('aegis:telemetry', listener);
    let active = true;
    ipcRenderer.invoke('aegis:telemetryStatus').then(value => { if (active) callback(value); }).catch(() => {});
    return () => { active = false; ipcRenderer.removeListener('aegis:telemetry', listener); };
  }
}));
