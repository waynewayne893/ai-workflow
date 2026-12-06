import { closeSync, existsSync, fsyncSync, openSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

export type WriteFault = 'before-write' | 'after-commit';
export class StateFile<T> {
  path: string;
  constructor(path: string, initial?: T) {
    this.path = path;
    if (initial !== undefined) {
      if (existsSync(path)) throw new Error('STATE_ALREADY_EXISTS');
      this.write(initial);
    } else {
      this.read();
    }
  }

  read(): T {
    return JSON.parse(readFileSync(this.path, 'utf8'));
  }

  write(value: T, fault?: WriteFault) {
    if (fault === 'before-write') throw new Error('INJECTED_WRITE_FAILURE');
    const temporary = this.path + '.new';
    const fd = openSync(temporary, 'wx', 0o600);
    try {
      try {
        writeFileSync(fd, JSON.stringify(value) + '\n');
        fsyncSync(fd);
      } finally {
        closeSync(fd);
      }
      renameSync(temporary, this.path);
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

  update(change: (state: T) => void, fault?: WriteFault) {
    const state = this.read();
    change(state);
    this.write(state, fault);
  }
}
