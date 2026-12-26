// Site exportado, com as regras e os cabeçalhos de mobile/vercel.json, no Chrome sem janela. Sem internet: a API é
// simulada aqui, em outra porta, para as permissões do navegador valerem como em produção.
// Uso: npm --prefix mobile run test:site. Com SITE_DIR, testa uma pasta já exportada para http://127.0.0.1:8020.
const assert = require('node:assert/strict')
const {execFileSync, spawn} = require('node:child_process')
const fs = require('node:fs')
const http = require('node:http')
const os = require('node:os')
const path = require('node:path')

const PORT = 8019, SITE = `http://127.0.0.1:${PORT}`
const API_PORT = 8020, API = `http://127.0.0.1:${API_PORT}`
const PUBLISHED_API = 'https://guia-bdo-api.vercel.app'
const MOBILE = path.join(__dirname, '../mobile')
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'guia-bdo-site-'))
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))

// API simulada
const WORDS = ['Minério', 'Madeira de Lei', 'Poção', 'Pedra com um nome bem comprido para quebrar a linha']
const item = id => ({id, name: `${WORDS[id % 4]} ${id}`, nameEn: `Item ${id}`, iconUrl: id % 4 ? null : `/items/${id}/icon?v=0a1b2c3d`})
const page = (from, count) => Array.from({length: count}, (_, i) => item(from + i))
const price = {sid: 0, minEnhance: 0, maxEnhance: 0, basePrice: 1940, currentStock: 26, totalTrades: 51292,
  priceMin: 730, priceMax: 4090, lastSoldPrice: 1970, lastSoldAt: null}
let apiDown = false
function api(url) {
  const error = (status, type) => [status, {type, message: 'Mensagem.', action: 'Ação.', statusCode: status}]
  if (apiDown) return error(502, 'UPSTREAM_UNAVAILABLE')
  const route = url.pathname, id = Number(route.split('/')[2])
  if (route === '/categories') {
    const names = ['Alquimia', 'Culinária', 'Poções', 'Materiais', 'Aprimoramento', 'Cristais', 'Equipamentos', 'Ferramentas', 'Outros']
    return [200, [{key: 'todos', name: 'Todos', subs: []}, ...names.map((name, i) => (
      {key: `c${i}`, name, subs: i === 1 ? [{key: 'pratos', name: 'Pratos'}] : []}))]]
  }
  if (route === '/game') return [200, {patch: '2026-12-24'}]
  if (route === '/browse') {
    const offset = Number(url.searchParams.get('offset'))
    if (url.searchParams.get('category') === 'nada') return error(422, 'INVALID_CATEGORY')
    return [200, {total: 95, items: page(1000 + offset, Math.min(30, 95 - offset))}]
  }
  if (route === '/search') return [200, page(2000, 50)]
  if (id === 999) return error(404, 'ITEM_NOT_FOUND')
  if (route.endsWith('/sources')) return [200, []]
  if (route.endsWith('/uses')) return [200, {total: 40, nextOffset: 30, items: page(4000, 30).map(i => ({...i, methods: [{type: 'HEAT', station: null}], quantity: 3, level: null}))}]
  // Alguns itens têm vários métodos, que só trocam o último ingrediente.
  if (route === '/items/1003/recipes') return [200, Array.from({length: 7}, (_, n) => ({ids: [`m${n}`], type: 'COOK', station: null, ingredients: [...page(3000, 2), item(3100 + n)].map(i => ({...i, quantity: 2}))}))]
  if (route.endsWith('/recipes')) return [200, [{ids: ['r'], type: 'COOK', station: null, ingredients: page(3000, 4).map(i => ({...i, quantity: 2}))}]]
  if (route.startsWith('/market/')) return [200, {...item(id), region: 'sa', enhancements: [price]}]
  if (route.startsWith('/items/')) return [200, {...item(id), category: 'Consumível', description: 'Efeitos: EXP de Saúde +75.',
    stats: {Peso: '0,1 LT'}, classes: [], source: 'Dados do jogo na SA', versions: 1}]
  return error(404, 'NOT_FOUND')
}

const TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.ico': 'image/x-icon'}
const PIXEL = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')
const apiServer = () => http.createServer((request, response) => {
  const url = new URL(request.url, API)
  if (url.pathname.endsWith('/icon')) return response.writeHead(200, {'content-type': 'image/png'}).end(PIXEL)
  const [status, body] = api(url)
  response.writeHead(status, {'content-type': 'application/json', 'access-control-allow-origin': SITE})
  response.end(JSON.stringify(body))
})
const config = JSON.parse(fs.readFileSync(path.join(MOBILE, 'vercel.json'), 'utf8'))
const matches = (source, pathname) => new RegExp(`^${source}$`).test(pathname)
/** Os cabeçalhos da publicação, com a API simulada no lugar da verdadeira. */
const headersOf = pathname => Object.fromEntries((config.headers ?? []).filter(({source}) => matches(source, pathname))
  .flatMap(({headers}) => headers).map(({key, value}) => [key.toLowerCase(), value.replaceAll(PUBLISHED_API, API)]))
// Como a Vercel: primeiro o arquivo, depois a regra.
const siteServer = root => http.createServer((request, response) => {
  const {pathname} = new URL(request.url, SITE)
  const find = name => { const file = path.join(root, path.normalize(decodeURIComponent(name)), name.endsWith('/') ? 'index.html' : ''); return fs.existsSync(file) && fs.statSync(file).isFile() ? file : null }
  const file = find(pathname) ?? find(config.rewrites.find(({source}) => matches(source, pathname))?.destination ?? pathname)
  if (!file) return response.writeHead(404, headersOf(pathname)).end()
  response.writeHead(200, {'content-type': TYPES[path.extname(file)] ?? 'application/octet-stream', ...headersOf(pathname)})
  fs.createReadStream(file).pipe(response)
})

async function startChrome() {
  const names = [process.env.CHROME_PATH, 'google-chrome-stable', 'google-chrome', 'chromium'].filter(Boolean)
  const found = names.find(name => { try { execFileSync(name, ['--version'], {stdio: 'ignore'}); return true } catch { return false } })
  assert.ok(found, 'Chrome não encontrado. Informe CHROME_PATH.')
  const profile = path.join(temp, 'chrome')
  const chrome = spawn(found, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', 'about:blank'], {stdio: 'ignore'})
  const file = path.join(profile, 'DevToolsActivePort')
  for (let i = 0; i < 100 && !fs.existsSync(file); i++) await sleep(100)
  await sleep(200)
  return {chrome, debug: `http://127.0.0.1:${fs.readFileSync(file, 'utf8').split('\n')[0]}`}
}

async function openTab(debug) {
  const target = await (await fetch(`${debug}/json/new?about:blank`, {method: 'PUT'})).json()
  const socket = new WebSocket(target.webSocketDebuggerUrl)
  await new Promise(resolve => { socket.onopen = resolve })
  const waiting = new Map(), problems = []
  let last = 0
  socket.onmessage = ({data}) => {
    const message = JSON.parse(data)
    if (message.id) { waiting.get(message.id)(message); waiting.delete(message.id) }
    if (message.method === 'Runtime.exceptionThrown') problems.push(message.params.exceptionDetails.exception?.description)
    if (message.method === 'Log.entryAdded' && message.params.entry.source === 'security') problems.push(message.params.entry.text)
    if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') problems.push(message.params.args.map(a => a.value).join(' '))
  }
  const send = (method, params = {}) => new Promise(resolve => {
    waiting.set(++last, resolve)
    socket.send(JSON.stringify({id: last, method, params}))
  })
  await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable')
  const run = async expression => {
    const {result} = await send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise: true})
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception.description)
    return result.result.value
  }
  const until = async (expression, what = expression) => {
    for (let i = 0; i < 80; i++) { if (await run(expression).catch(() => false)) return; await sleep(50) }
    throw new Error(`Esperou por ${what} em ${await run('location.href')}: ${(await run('document.body.innerText')).slice(0, 300)}`)
  }
  const shows = text => until(`document.body.innerText.includes(${JSON.stringify(text)})`, text)
  const size = (width, height) => send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: 1, mobile: false})
  const visit = async address => { await send('Page.navigate', {url: SITE + address}); await until(`location.href==='${SITE + address}'&&document.readyState==='complete'`) }
  const key = async (name, code, text) => {
    const event = {key: name, code: name, windowsVirtualKeyCode: code, text}
    await send('Input.dispatchKeyEvent', {type: 'keyDown', ...event})
    await send('Input.dispatchKeyEvent', {type: 'keyUp', ...event})
    await sleep(100)
  }
  // O último visível: telas cobertas continuam na página, ocultas.
  const at = text => run(`(()=>{const e=[...document.querySelectorAll('a,button')].filter(e=>e.getClientRects().length&&e.innerText.split('\\n')[0]===${JSON.stringify(text)}).at(-1);
    if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`)
  const click = async (text, options = {}) => {
    const point = await at(text)
    assert.ok(point, `Sem alvo: ${text}`)
    for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', {type, ...point, button: 'left', clickCount: 1, ...options})
    await sleep(200)
  }
  return {send, run, until, shows, size, visit, key, click, problems}
}

const place = 'location.pathname+location.search'
const tests = {
  async 'Link direto, nome antigo, recarregar, voltar e avançar'({visit, shows, run, click, until, send}) {
    await visit('/item/nome-antigo-1002')
    await shows('Poção 1002')
    await click('Madeira de Lei 3001')
    await until(`${place}==='/item/madeira-de-lei-3001-3001'`)
    await send('Page.reload'); await sleep(300); await shows('Item 3001')
    await run('history.back()'); await until(`${place}==='/item/nome-antigo-1002'`); await shows('Item 1002')
    await run('history.forward()'); await until(`${place}==='/item/madeira-de-lei-3001-3001'`)
    await visit('/item/x-1002'); await shows('Item 1002')
    await click('Voltar'); await shows('Mais vendidos primeiro'); await until(`${place}==='/'`)
  },
  async 'Voltar mantém a posição da lista'({visit, shows, size, run, send, until}) {
    const top = `[...document.querySelectorAll('*')].find(e=>e.getClientRects().length&&e.scrollHeight>e.clientHeight+20&&getComputedStyle(e).overflowY==='auto').scrollTop`
    for (const [width, address] of [[390, '/'], [390, '/busca?q=pedra'], [1280, '/'], [1280, '/busca?q=pedra']]) {
      await size(width, 600)
      await visit(address); await shows('Item '); await sleep(400)
      await send('Input.dispatchMouseEvent', {type: 'mouseWheel', x: 200, y: 400, deltaX: 0, deltaY: 300}); await sleep(600)
      const before = await run(top)
      assert.equal(before, 300)
      for (let i = 0; i < 2; i++) {
        await run(`[...document.querySelectorAll('a')].find(a=>a.getBoundingClientRect().top>300&&/Item/.test(a.innerText)).click()`)
        await until(`location.pathname.startsWith('/item/')`); await shows('Preço base')
        await run('history.back()'); await until(`${place}==='${address}'`); await sleep(200)
        assert.equal(await run(top), before, `${address} em ${width}`)
      }
    }
  },
  async 'Endereço que não existe leva ao início'({visit, shows, click, until}) {
    for (const address of ['/item/x-999', '/item/sopa', '/categoria/nada', '/nada/nada']) {
      await visit(address); await shows('Página não encontrada')
      await click('Ir para o início'); await shows('Mais vendidos primeiro'); await until(`${place}==='/'`)
    }
  },
  async 'De 360 a 1.920 px: colunas, linhas curtas e nenhuma rolagem horizontal'({visit, shows, size, run, send}) {
    const shots = process.env.SITE_SHOTS
    // Colunas da lista e da ficha em cada largura.
    for (const [width, height, columns, parts] of [[360, 740, 1, 1], [390, 844, 1, 1], [768, 1024, 2, 1], [1024, 768, 3, 2], [1440, 900, 3, 2], [1920, 1080, 3, 2]]) {
      await size(width, height)
      for (const [address, ready] of [['/', 'Minério 1000'], ['/categoria/c1?tipo=pratos', 'Minério 1000'], ['/busca?q=item', 'Minério 2000'], ['/item/x-1002', 'Preço base'], ['/nada', 'Página não encontrada']]) {
        await visit(address); await shows(ready); await sleep(150)
        const where = `${address} em ${width}`
        // As abas do celular rolam de lado de propósito, dentro da própria faixa.
        const wide = await run(`(()=>{const seen=e=>e.getClientRects().length&&!e.closest('[data-rola]');
          for(const e of document.querySelectorAll('*'))if(e.scrollWidth>e.clientWidth&&['auto','scroll'].includes(getComputedStyle(e).overflowX)&&e.clientHeight<70)e.dataset.rola='';
          return [...document.querySelectorAll('#root *')].filter(e=>seen(e)&&e.getBoundingClientRect().right>innerWidth+.5).length+(document.documentElement.scrollWidth>innerWidth?1:0)})()`)
        assert.equal(wide, 0, `Passa da largura: ${where}`)
        const line = await run(`Math.max(...[...document.querySelectorAll('#root *')].filter(e=>e.getClientRects().length&&!e.children.length&&e.innerText?.length>20).map(e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect().width}))`)
        assert.ok(line <= 720, `Linha de ${line} px: ${where}`)
        if (ready.startsWith('Minério')) {
          const lefts = await run(`new Set([...document.querySelectorAll('a,button')].filter(e=>e.getClientRects().length&&/\\nItem /.test(e.innerText)).map(e=>Math.round(e.getBoundingClientRect().left))).size`)
          assert.equal(lefts, columns, `Colunas: ${where}`)
        }
        if (address.startsWith('/item')) {
          const lefts = await run(`new Set([...document.querySelectorAll('h2')].filter(e=>e.getClientRects().length&&['Atributos','Receita','Mercado'].includes(e.innerText)).map(e=>Math.round(e.getBoundingClientRect().left))).size`)
          const side = await run(`(()=>{const x=t=>[...document.querySelectorAll('*')].filter(e=>!e.children.length&&e.innerText===t&&e.getClientRects().length)[0].getBoundingClientRect().left;return Math.abs(x('Receita')-x('Efeitos: EXP de Saúde +75.'))>100?2:1})()`)
          assert.equal(side, parts, `Partes da ficha: ${where} (${lefts})`)
        }
        if (shots) fs.writeFileSync(path.join(shots, `${width}${address.replace(/\W+/g, '-')}.png`), Buffer.from((await send('Page.captureScreenshot')).result.data, 'base64'))
      }
    }
  },
  async 'Teclado: Enter busca e abre, foco visível, Esc fecha o modal'({visit, shows, run, key, send, until}) {
    await visit('/'); await shows('Minério 1000')
    await run(`document.querySelector('input').focus()`)
    await send('Input.insertText', {text: 'pedra'})
    await key('Enter', 13, '\r')
    await until(`${place}==='/busca?q=pedra'`); await shows('Minério 2000')
    const names = []
    for (let i = 0; i < 20 && !names.at(-1)?.startsWith('Minério 2000'); i++) {
      await key('Tab', 9)
      const [name, outline] = await run(`[document.activeElement.innerText,(s=>s.outlineStyle+' '+s.outlineWidth+' '+s.outlineColor)(getComputedStyle(document.activeElement))]`)
      assert.equal(outline, 'solid 2px rgb(254, 254, 245)', `Foco invisível em ${name}`)
      names.push(name)
    }
    await key('Enter', 13, '\r')
    await until(`${place}==='/item/minerio-2000-2000'`)
    apiDown = true
    try {
      await visit('/'); await until(`!!document.querySelector('[role=dialog]')`)
      assert.ok(await run(`document.querySelector('[role=dialog]').contains(document.activeElement)`), 'Foco fora do modal')
      await key('Escape', 27)
      await until(`!document.querySelector('[role=dialog] [role=alert]')`, 'modal fechado')
    } finally { apiDown = false }
  },
  async 'Links de verdade: Ctrl abre outra aba e a atual não muda'({visit, shows, run, click, until, send, debug}) {
    await visit('/'); await shows('Minério 1000')
    const links = await run(`Object.fromEntries([...document.querySelectorAll('a')].map(a=>[a.innerText.split('\\n')[0],a.getAttribute('href')]))`)
    assert.equal(links['Minério 1000'], '/item/minerio-1000-1000')
    assert.equal(links['Culinária'], '/categoria/c1')
    const pages = async () => (await (await fetch(debug + '/json')).json()).filter(({type}) => type === 'page').map(({url}) => url)
    await click('Minério 1000', {modifiers: 2})
    for (let i = 0; i < 40 && !(await pages()).includes(SITE + '/item/minerio-1000-1000'); i++) await sleep(50)
    assert.ok((await pages()).includes(SITE + '/item/minerio-1000-1000'), 'Nova aba não abriu')
    assert.equal(await run(place), '/')
    await send('Page.bringToFront')
    // Sem tecla, abre aqui mesmo, sem recarregar o site.
    await run('window.same=true'); await click('Minério 1000')
    await until(`${place}==='/item/minerio-1000-1000'`); assert.equal(await run('window.same'), true)
    assert.equal(await run(`[...document.querySelectorAll('a')].find(a=>a.innerText.startsWith('Madeira de Lei 3001')).getAttribute('href')`), '/item/madeira-de-lei-3001-3001')
  },
  async 'Título e descrição por página'({visit, until, run}) {
    for (const [address, title, about] of [
      ['/', 'Guia BDO', /Mercado Central/], ['/categoria/c1', 'Culinária | Guia BDO', /Culinária/],
      ['/categoria/c1?tipo=pratos', 'Culinária: Pratos | Guia BDO', /Pratos/], ['/busca?q=sopa', 'Busca por sopa | Guia BDO', /sopa/],
      ['/item/x-1002', 'Poção 1002 | Guia BDO', /EXP de Saúde/], ['/item/x-999', 'Página não encontrada | Guia BDO', /não existir/]]) {
      await visit(address); await until(`document.title===${JSON.stringify(title)}`, title)
      await until(`(m=>m.length===1&&${about}.test(m[0].content))(document.querySelectorAll('meta[name=description]'))`, `descrição ${about}`)
      assert.equal(await run(`document.querySelectorAll('meta[name=robots][content=noindex]').length`), address.endsWith('999') ? 1 : 0)
    }
    await visit('/'); await until(`document.title==='Guia BDO'&&!!document.querySelector('a[href="/item/minerio-1000-1000"]')`)
    await run(`document.querySelector('a[href="/item/minerio-1000-1000"]').click()`)
    await until(`document.title==='Minério 1000 | Guia BDO'`)
    await run('history.back()'); await until(`document.title==='Guia BDO'`)
  },
  async 'Métodos: abrem por clique e teclado, e Voltar mantém o aberto e a posição'({visit, shows, run, click, key, until, size, send}) {
    const heads = `[...document.querySelectorAll('[aria-expanded]')].filter(e=>e.getClientRects().length)`
    const state = () => run(`${heads}.map(e=>e.getAttribute('aria-expanded')+' '+e.innerText.replace(/\\n+/g,' '))`)
    await size(390, 600); await visit('/item/x-1003'); await shows('Método 1')
    assert.deepEqual((await state()).slice(0, 2), ['false Método 1 Culinária com Poção 3100', 'false Método 2 Culinária com Madeira de Lei 3101'].map((line, n) => line.replace(/com .*/, `com ${item(3100 + n).name}`)))
    await click('Método 2')
    assert.match((await state())[1], /^true/)
    await run(`${heads}[2].focus()`)
    await key('Enter', 13, '\r'); assert.match((await state())[2], /^true/)
    await key(' ', 32, ' '); assert.match((await state())[2], /^false/)
    const top = `[...document.querySelectorAll('*')].find(e=>e.getClientRects().length&&e.scrollHeight>e.clientHeight+20&&getComputedStyle(e).overflowY==='auto').scrollTop`
    await click(item(3101).name); await until(`location.pathname.endsWith('-3101')`); await shows('Item 3101')
    // A rolagem que o clique deixou é a que Voltar tem de devolver.
    await run('history.back()'); await until(`location.pathname==='/item/x-1003'`); await sleep(200)
    assert.match((await state())[1], /^true/)
    assert.ok(await run(top) > 100)
    const link = await run(`(r=>r.top>=0&&r.bottom<=innerHeight)([...document.querySelectorAll('a')].find(a=>a.getClientRects().length&&a.innerText.startsWith('${item(3101).name}')).getBoundingClientRect())`)
    assert.ok(link, 'O ingrediente tocado saiu da tela')
  },
  async 'O que dá para fazer: links de verdade, e Voltar retorna'({visit, shows, run, click, until}) {
    await visit('/item/x-1002'); await shows('O que dá para fazer'); await shows('usa 3')
    assert.equal(await run(`[...document.querySelectorAll('a')].filter(a=>a.innerText.includes('usa 3')).length`), 5)
    await click('Ver todos (40)')
    assert.equal(await run(`[...document.querySelectorAll('a')].filter(a=>a.innerText.includes('usa 3')).length`), 30)
    await click('Madeira de Lei 4001'); await until(`${place}==='/item/madeira-de-lei-4001-4001'`); await shows('Item 4001')
    await run('history.back()'); await until(`${place}==='/item/x-1002'`)
  },
  async 'Data dos dados do jogo no início'({visit, shows}) {
    await visit('/'); await shows('Dados do jogo de 24/12/2026')
  },
  async 'Cabeçalhos de segurança: o site funciona, e o resto é barrado'({visit, shows, run, until, problems}) {
    for (const address of ['/', '/item/x-1000']) {
      const {headers} = await fetch(SITE + address)
      assert.equal(headers.get('x-content-type-options'), 'nosniff')
      assert.equal(headers.get('x-frame-options'), 'DENY')
      assert.equal(headers.get('referrer-policy'), 'no-referrer')
      assert.match(headers.get('content-security-policy'), /frame-ancestors 'none'/)
      assert.doesNotMatch(headers.get('content-security-policy'), /unsafe-eval|script-src[^;]*unsafe-inline|\*/)
    }
    await visit('/'); await shows('Minério 1000')
    await until(`[...document.images].some(i=>i.src.startsWith('${API}/items/1000/icon')&&i.naturalWidth>0)`, 'imagem da API')
    await until(`[...document.fonts].some(f=>f.status==='loaded')`, 'fonte embutida')
    assert.deepEqual(problems, [])
    // O que um texto malicioso tentaria: script na página, consulta e imagem de outro lugar.
    const blocked = await run(`(async()=>{const seen=[];addEventListener('securitypolicyviolation',e=>seen.push(e.effectiveDirective));
      const s=document.createElement('script');s.textContent='window.invaded=true';document.head.append(s);
      await fetch('http://127.0.0.1:9/x').catch(()=>{});new Image().src='http://127.0.0.1:9/x.png';
      await new Promise(r=>setTimeout(r,200));return [window.invaded??false,seen.sort()]})()`)
    assert.deepEqual(blocked, [false, ['connect-src', 'img-src', 'script-src-elem']])
    problems.length = 0
  },
  async 'Arquivo que não existe não vira página'() {
    assert.equal((await fetch(`${SITE}/_expo/static/js/web/antigo.js`)).status, 404)
    const bundle = (await (await fetch(SITE)).text()).match(/src="(\/_expo\/static[^"]+)"/)[1]
    assert.match((await fetch(SITE + bundle)).headers.get('cache-control'), /max-age=31536000, immutable/)
    assert.equal((await fetch(SITE)).headers.get('cache-control'), null)
  },
  async 'Nada fica gravado no navegador'({visit, shows, run, click}) {
    await visit('/'); await shows('Minério 1000'); await click('Culinária'); await click('Pratos')
    await visit('/busca?q=pedra'); await shows('Minério 2000'); await click('Minério 2000'); await shows('Preço base')
    assert.deepEqual(await run(`(async()=>[localStorage.length,sessionStorage.length,document.cookie,(await indexedDB.databases()).length,(await caches.keys()).length,(await navigator.serviceWorker.getRegistrations()).length])()`), [0, 0, '', 0, 0, 0])
  },
}

async function main() {
  const root = process.env.SITE_DIR ?? path.join(temp, 'site')
  const site = siteServer(root), data = apiServer()
  // Antes de exportar, para avisar logo se a porta estiver ocupada.
  for (const [server, port] of [[site, PORT], [data, API_PORT]]) await new Promise((resolve, reject) => server.once('error', reject).listen(port, '127.0.0.1', resolve))
  if (!process.env.SITE_DIR) {
    execFileSync('npx', ['expo', 'export', '--platform', 'web', '--clear', '--output-dir', root],
      {cwd: MOBILE, env: {...process.env, EXPO_PUBLIC_API_URL: API}, stdio: ['ignore', 'ignore', 'inherit']})
  }
  const {chrome, debug} = await startChrome()
  let failed = 0
  try {
    for (const [name, test] of Object.entries(tests)) {
      const tab = await openTab(debug)
      await tab.size(1280, 800)
      try {
        await test({...tab, debug})
        assert.deepEqual(tab.problems, [], 'Erros no console')
        console.log(`ok     ${name}`)
      } catch (error) {
        failed += 1
        console.log(`falhou ${name}\n       ${error.message}`)
      }
      await tab.send('Page.close')
    }
  } finally {
    const closed = new Promise(resolve => chrome.once('exit', resolve))
    chrome.kill(); await closed
    for (const server of [site, data]) { server.closeAllConnections(); server.close() }
    fs.rmSync(temp, {recursive: true, force: true, maxRetries: 5, retryDelay: 200})
  }
  process.exitCode = failed ? 1 : 0
}
main().catch(error => {
  fs.rmSync(temp, {recursive: true, force: true})
  console.error(error.code === 'EADDRINUSE'
    ? `A porta ${PORT} está ocupada. Outro npm run test:site deve estar em andamento: espere ele terminar e tente de novo.`
    : error)
  process.exit(1)
})
