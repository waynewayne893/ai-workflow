import descriptor from '../interfaces/native-capability-descriptor.schema.json' with { type: 'json' };
import event from '../interfaces/native-event-envelope.schema.json' with { type: 'json' };
import fixture from '../interfaces/native-adapter-fixture.schema.json' with { type: 'json' };

type Shape = {
  $schema?: string; $id?: string; title?: string; $defs?: Record<string, Shape>; $ref?: string;
  type?: 'object'|'array'|'string'|'integer'|'null'; enum?: unknown[]; pattern?: string;
  minimum?: number; maximum?: number; minItems?: number; items?: Shape;
  anyOf?: Shape[]; properties?: Record<string, Shape>; required?: string[]; additionalProperties?: boolean;
};
const keywords = new Set(['$schema','$id','title','$defs','$ref','type','enum','pattern','minimum',
  'maximum','minItems','items','anyOf','properties','required','additionalProperties']);
const plain = (value: unknown): value is Record<string,unknown> =>
  value !== null && typeof value === 'object'
  && [null,Object.prototype].includes(Object.getPrototypeOf(value));

export function jsonValue(value: unknown, ancestors = new Set<object>()): boolean {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return true;
  if (typeof value === 'number') return Number.isFinite(value);
  if (!Array.isArray(value) && !plain(value)) return false;
  if (ancestors.has(value)) return false;
  ancestors.add(value);
  const valid = Array.isArray(value)
    ? Object.keys(value).length === value.length && Array.from(value).every(item => jsonValue(item,ancestors))
    : Reflect.ownKeys(value).length === Object.keys(value).length
      && Object.values(value).every(item => jsonValue(item,ancestors));
  ancestors.delete(value);
  return valid;
}

function accepts(value: unknown, shape: Shape, root: Shape): boolean {
  if (Object.keys(shape).some(key => !keywords.has(key))) throw new Error('UNSUPPORTED_INTERFACE_SCHEMA_KEYWORD');
  if (shape.$ref) {
    const name = /^#\/\$defs\/([a-z_]+)$/.exec(shape.$ref)?.[1];
    if (!name || !root.$defs || !Object.hasOwn(root.$defs,name)) throw new Error('INVALID_INTERFACE_SCHEMA_REF');
    return accepts(value,root.$defs[name],root);
  }
  if (shape.anyOf && !shape.anyOf.some(option => accepts(value,option,root))) return false;
  if (shape.enum && !shape.enum.some(item => item === value)) return false;
  switch (shape.type) {
    case 'object': {
      if (!plain(value)) return false;
      const fields = shape.properties ?? {};
      return (shape.required ?? []).every(key => Object.hasOwn(value,key))
        && Object.keys(value).every(key => Object.hasOwn(fields,key)
          ? accepts(value[key],fields[key],root) : shape.additionalProperties !== false);
    }
    case 'array':
      return Array.isArray(value) && value.length >= (shape.minItems ?? 0)
        && (!shape.items || value.every(item => accepts(item,shape.items!,root)));
    case 'string':
      return typeof value === 'string' && (!shape.pattern || new RegExp(shape.pattern,'u').test(value));
    case 'integer':
      return typeof value === 'number' && Number.isInteger(value)
        && value >= (shape.minimum ?? -Infinity) && value <= (shape.maximum ?? Infinity);
    case 'null': return value === null;
    case undefined: return true;
    default: throw new Error('UNSUPPORTED_INTERFACE_SCHEMA_TYPE');
  }
}

// The bundled schemas are the only schema inputs. Payloads must be JSON values.
function validate(value: unknown, definition: unknown) {
  const schema = definition as Shape;
  return jsonValue(value) && accepts(value,schema,schema);
}
export const validateDescriptor = (value: unknown) => validate(value,descriptor);
export const validateEnvelope = (value: unknown) => validate(value,event);
export const validateFixture = (value: unknown) => validate(value,fixture);
