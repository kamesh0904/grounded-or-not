// Keep the original launch command working for existing users.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const launch = spawnSync(process.platform === 'win32' ? 'python' : 'python3',
  [fileURLToPath(new URL('run.py', import.meta.url)), 'serve'], { stdio: 'inherit' });
if (launch.error) console.error(launch.error.message);
process.exitCode = launch.status ?? 1;
