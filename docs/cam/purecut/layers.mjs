import fs from 'node:fs'
import assert from 'node:assert/strict'
import { generateStepLevels } from './src/engine/toolpaths/pocket'
import { convertProjectUnits } from './src/utils/units'
import { decodeProjectFormat } from './src/store/helpers/projectFormat'
import { resolve } from 'node:path'

const results = []
for (const trial of ['boundary','controlled']) {
  for (const source of ['inch','mm']) {
    const raw = fs.readFileSync(resolve(process.argv[2], 'pc-'+trial, 'plate-'+source+'-v1.json'), 'utf8')
    const { project } = decodeProjectFormat(JSON.parse(raw))
    for (const units of ['inch','mm']) {
      const converted = convertProjectUnits(project, units)
      for (const op of converted.operations.filter(o => o.kind !== 'drilling')) {
        const feature = converted.features.find(f => f.id === op.target.featureIds[0])
        const {z_top: top, z_bottom: bottom} = feature
        const step = op.stepdown
        const levels = generateStepLevels(top, bottom, step)
        const posted = levels.map(z => (z - converted.origin.z).toFixed(6))
        const repeated = new Set(posted).size < posted.length
        assert.equal(repeated, trial === 'boundary' && units === 'inch')
        assert.equal(levels.at(-1), bottom)
        results.push({trial, source, units, operation: op.kind, top, bottom, step, levels, posted})
      }
    }
  }
}
console.log(JSON.stringify(results, null, 2))
