import { m02Examples, m03Fixtures } from './fixtures.ts';

const result = {
  provenance: 'SYNTHETIC',
  m02_source_commit: '2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030',
  m03_source_commit: '4b8b92226e727385abc288f994b86e51ee0e4cef',
  experimental_interface: '0.2.0-experimental.3',
  m02_examples: m02Examples(),
  m03_fixtures: m03Fixtures(),
};
process.stdout.write(JSON.stringify(result, null, 2) + '\n');
