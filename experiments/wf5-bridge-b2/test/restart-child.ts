import { setup, task } from './fixtures.ts';
const [dir, stage] = process.argv.slice(2);
const target = task();
const child = setup(dir,false);
child.approve(target);
child.bridge.start(target,child.projection(target), stage === 'after-intent'
  ? { crash: 'after-intent' } : { crash: 'after-submit', launch: stage === 'in-flight' ? 'in-flight' : 'response-lost' });
throw new Error('CRASH_BOUNDARY_NOT_REACHED');
