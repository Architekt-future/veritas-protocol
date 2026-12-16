import assert from 'node:assert/strict';
import { lstatSync, realpathSync } from 'node:fs';
import { isAbsolute } from 'node:path';

// Harness-controlled only. Never accept DSNs or inherit general libpq settings.
export function rehearsalPgEnv(source = process.env) {
  let host = '127.0.0.1';
  const socket = source.VERITAS_REHEARSAL_PGSOCKET;
  if (socket !== undefined) {
    assert(isAbsolute(socket) && !socket.includes(','), 'expected one absolute Unix-socket directory');
    const st = lstatSync(socket);
    assert(st.isDirectory() && !st.isSymbolicLink() &&
      st.uid === process.getuid() && (st.mode & 0o077) === 0,
    'expected a private Unix-socket directory owned by the harness');
    host = realpathSync(socket);
    assert(!host.includes(','), 'expected one Unix-socket directory');
  }
  return {
    PATH: source.PATH ?? '/usr/bin:/bin',
    LD_LIBRARY_PATH: source.LD_LIBRARY_PATH ?? '',
    PGHOST: host, PGPORT: '55438', PGDATABASE: 'veritas_shared_launch_lab',
    PGUSER: 'agent', PGSSLMODE: 'disable', PGCONNECT_TIMEOUT: '4'
  };
}
