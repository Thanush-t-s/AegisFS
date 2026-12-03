const base = require('../desktop/electron-builder.config.cjs');
module.exports = {
  ...base,
  directories: {output: process.env.AEGISFS_INSTALLER_OUTPUT},
  artifactName: 'AegisFS-Setup-${version}-x64.${ext}',
  win: {...base.win, target: [{target:'nsis', arch:['x64']}]},
  nsis: {
    oneClick: true, perMachine: false, packElevateHelper: false,
    createDesktopShortcut: false, createStartMenuShortcut: false,
    deleteAppDataOnUninstall: false, runAfterFinish: false,
    include: process.env.AEGISFS_NSIS_INCLUDE
  }
};
