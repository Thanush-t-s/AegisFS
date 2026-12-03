module.exports = {
  appId: 'org.aegisfs.research', productName: 'AegisFS',
  directories: {output: process.env.AEGISFS_PACKAGE_OUTPUT},
  asar: true,
  files: ['main.cjs', 'supervisor.cjs', 'preload.cjs', 'telemetry.cjs', 'package.json', 'node_modules/ws/**/*'],
  extraResources: [
    {from: '../frontend/out', to: 'frontend', filter: ['**/*', '!**/*.map']},
    {from: process.env.AEGISFS_PACKAGE_STAGING + '/backend', to: 'backend'},
    {from: process.env.AEGISFS_PACKAGE_STAGING + '/model', to: 'model'},
    {from: process.env.AEGISFS_PACKAGE_STAGING + '/release-data', to: 'release-data'},
    {from: process.env.AEGISFS_PACKAGE_STAGING + '/notices', to: 'notices'}
  ],
  win: {target: [{target: 'dir', arch: ['x64']}], icon: '../packaging/icon.ico', signExecutable: false}
};
