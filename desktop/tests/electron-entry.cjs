'use strict';
// Loaded only by the explicit test driver, before the normal main module.
const {app} = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const root = process.env.AEGISFS_TEST_WATCH_ROOT;
const profile = path.join(path.dirname(root), 'profile');
if (path.basename(root) !== 'watch' || path.basename(path.dirname(root)).indexOf('aegisfs-e2e-') !== 0 ||
    fs.realpathSync(path.dirname(path.dirname(root))) !== fs.realpathSync(os.tmpdir()) ||
    fs.realpathSync(path.dirname(root)) !== path.dirname(root) ||
    fs.realpathSync(profile) !== profile || fs.realpathSync(root) !== root) throw Error('Invalid test profile');
app.setPath('userData', profile);
const childProcess = require('node:child_process');
const originalSpawn = childProcess.spawn;
childProcess.spawn = (...args) => {
  const child = originalSpawn(...args);
  if (Array.isArray(args[1]) && args[1].includes('backend.app.server')) {
    global.testBackendPid = child.pid;
    global.testBackendSpawnNs = process.hrtime.bigint();
  }
  return child;
};
require('../main.cjs');
