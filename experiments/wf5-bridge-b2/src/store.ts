import { closeSync, existsSync, fsyncSync, openSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';

// Every writer for a path in this isolate shares the same version. No
// snapshot token survives an isolate restart.
const versions = new Map<string, number>();
type Condition = () => boolean;
type Update = { revision: number; beforeCommit?: Condition };
const updates = new WeakMap<object, Update>();
export class StateChanged extends Error {
  constructor() { super('MOCK_STATE_CHANGED'); }
}

export type WriteFault = 'before-write' | 'after-commit';
export class StateFile<T extends object> {
  path: string;
  constructor(path: string, initial?: T) {
    this.path = resolve(path);
    if (initial !== undefined) {
      if (existsSync(path)) throw new Error('STATE_ALREADY_EXISTS');
      this.write(initial);
    } else {
      this.read();
    }
  }

  revision() { return versions.get(this.path) ?? 0; }

  read(): T {
    return JSON.parse(readFileSync(this.path, 'utf8'));
  }

  write(value: T, fault?: WriteFault) {
    if (fault === 'before-write') throw new Error('INJECTED_WRITE_FAILURE');
    const update = updates.get(value);
    const bytes = JSON.stringify(value) + '\n';
    if (update && (this.revision() !== update.revision || update.beforeCommit?.() === false
        || this.revision() !== update.revision)) throw new StateChanged();
    // No callbacks run from here to the rename (the commit point).
    const temporary = this.path + '.new';
    const fd = openSync(temporary, 'wx', 0o600);
    try {
      try {
        writeFileSync(fd, bytes);
        fsyncSync(fd);
      } finally {
        closeSync(fd);
      }
      renameSync(temporary, this.path);
      versions.set(this.path, this.revision() + 1);
      const dir = openSync(dirname(this.path), 'r');
      try {
        fsyncSync(dir);
      } finally {
        closeSync(dir);
      }
    } finally {
      rmSync(temporary, { force: true });
    }
    if (fault === 'after-commit') throw new Error('INJECTED_WRITE_ACK_LOST');
  }

  update(change: (state: T) => void, fault?: WriteFault, beforeCommit?: Condition) {
    const revision = this.revision();
    const state = this.read();
    change(state);
    updates.set(state, { revision, beforeCommit });
    try { this.write(state, fault); }
    finally { updates.delete(state); }
  }
}
