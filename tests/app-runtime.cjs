// Carrega o app e o Expo Router de verdade no Node. Só o que é nativo é simulado.
const fs = require('node:fs')
const Module = require('node:module')
const path = require('node:path')
const ts = require('../mobile/node_modules/typescript')

const MOBILE = path.resolve(__dirname, '../mobile')
const SRC = path.join(MOBILE, 'src')
const fromApp = Module.createRequire(path.join(MOBILE, 'package.json'))

/** Módulos nativos: o nome e o que devolver no lugar. */
function simulate(modules) {
  const original = Module._load
  Module._load = function (request, parent, isMain) {
    const found = Object.keys(modules).find(name => request === name || request.startsWith(name + '/'))
    if (found) return modules[found]
    // Como o Metro no Android: a versão nativa de um arquivo vem antes da comum.
    if (request.startsWith('.') && parent?.filename.includes('node_modules')) {
      const base = path.resolve(path.dirname(parent.filename), request.replace(/\.js$/, ''))
      const native = [`${base}.android.js`, `${base}.native.js`].find(file => fs.existsSync(file))
      if (native) return original.call(this, native, parent, isMain)
    }
    return original.apply(this, arguments)
  }
  for (const image of ['.png', '.ttf', '.xml']) require.extensions[image] = module => { module.exports = 1 }
  for (const extension of ['.ts', '.tsx']) {
    require.extensions[extension] = (module, file) => {
      const source = fs.readFileSync(file, 'utf8')
      module._compile(ts.transpileModule(source, {fileName: file, compilerOptions: {
        jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true
      }}).outputText, file)
    }
  }
}

/** O que o Metro entrega ao roteador: um arquivo de src/app para cada rota. */
function routes() {
  const root = path.join(SRC, 'app')
  const files = fs.readdirSync(root, {recursive: true}).filter(file => /\.tsx?$/.test(file)).map(file => './' + file)
  const context = file => require(path.join(root, file))
  return Object.assign(context, {keys: () => files, resolve: file => file, id: 'rotas'})
}

module.exports = {fromApp, simulate, routes, SRC}
