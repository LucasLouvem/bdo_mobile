// NODE_PATH apontando para React e react-test-renderer da mesma versão do app.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const ts = require('../mobile/node_modules/typescript')
const runtime = require('node:module').createRequire(require.resolve('react-test-renderer'))
const React = runtime('react')
const {create, act} = require('react-test-renderer')
global.IS_REACT_ACT_ENVIRONMENT = true
const native = {StyleSheet:{create:x=>x}, Keyboard:{dismiss(){}}}
for (const name of 'ActivityIndicator Pressable ScrollView Text TextInput View SafeAreaView'.split(' ')) native[name]=name
// Renderiza todas as linhas no teste de componente, sem simular virtualização.
native.FlatList = function FlatList({
  data = [], renderItem, keyExtractor, ListHeaderComponent, ListEmptyComponent, ListFooterComponent
}) {
  const slot = part => typeof part === 'function' ? React.createElement(part) : part
  const rows = data.map((item,index) => React.createElement(
    React.Fragment, {key:keyExtractor?.(item,index) ?? item.id ?? index},
    renderItem({item,index})
  ))
  return React.createElement('FlatList', null, slot(ListHeaderComponent),
    rows.length ? rows : slot(ListEmptyComponent), slot(ListFooterComponent))
}
function load(file) {
  const source = fs.readFileSync(__dirname+'/../mobile/src/'+file,'utf8')
  const js = ts.transpileModule(source,{fileName:file,compilerOptions:{
    jsx:ts.JsxEmit.ReactJSX,module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022
  }}).outputText
  const exports = {}
  Function('exports','require',js)(exports,id=>id.startsWith('react-native')?native:
    id==='./market'?load('market.ts'):runtime(id))
  return exports
}
process.env.EXPO_PUBLIC_API_URL='https://mock.invalid/'
const Screen=load('MarketScreen.tsx').default
const iron={id:4001,name:'Minério de Ferro',nameEn:'Iron Ore'}
const detail={...iron,region:'SA',enhancements:[{
  sid:0,minEnhance:0,maxEnhance:0,basePrice:129000,currentStock:167772,
  totalTrades:200000,priceMin:120000,priceMax:300000,lastSoldPrice:null,lastSoldAt:null
}]}
const calls=[]
const empty='zzzinexistenteqaquatro'
global.fetch=async url=>{
  const target=new URL(url)
  calls.push(target)
  if(target.pathname==='/search')
    return Response.json(target.searchParams.get('q')===empty?[]:[iron])
  if(target.pathname==='/market/4001') return Response.json(detail)
  return Response.json({}, {status:404})
}
let ui
const text=node=>node.findAllByType('Text').map(t=>t.children.join('')).join(' ')
function noIds(){
  const labels=ui.root.findAll(n=>typeof n.type==='string')
    .flatMap(n=>[n.props.placeholder,n.props.accessibilityLabel])
  assert.doesNotMatch([text(ui.root),...labels].join(' '),/\bIDs?\b|\b4001\b/i)
}
async function tap(pattern){
  const button=ui.root.findAllByType('Pressable').find(b=>pattern.test(text(b)))
  assert.ok(button,'Botão ausente: '+pattern+' em '+text(ui.root))
  await act(async()=>{await button.props.onPress()})
}
async function search(query){
  await act(()=>ui.root.findByType('TextInput').props.onChangeText(query))
  await tap(/Buscar/i)
  noIds()
}
async function run(){
  await act(()=>{ui=create(React.createElement(Screen))})
  noIds()
  for(const query of ['Minério de Ferr','MINERIO DE FERR','IRON OR','Iron Ore']){
    calls.length=0
    await search(query)
    assert.equal(calls.length,1)
    assert.equal(calls[0].origin,'https://mock.invalid')
    assert.equal(calls[0].pathname,'/search')
    assert.equal(calls[0].searchParams.get('q'),query)
    assert.match(text(ui.root),/Minério de Ferro/)
    assert.doesNotMatch(text(ui.root),/129\.000/)
    await tap(/Minério de Ferro/)
    assert.deepEqual(calls.map(c=>c.pathname),['/search','/market/4001'])
    noIds()
    assert.match(text(ui.root),/Minério de Ferro.*129\.000.*167\.772/)
    console.log('PASS busca e seleção',query)
  }
  await search(empty)
  assert.equal(calls.at(-1).searchParams.get('q'),empty)
  assert.match(text(ui.root),/nenhum|não encontr|sem resultado/i)
  assert.doesNotMatch(text(ui.root),/Minério de Ferro|129\.000/)
  console.log('PASS lista vazia')
  for(const url of ['', 'sem-protocolo', 'https://', 'ftp://mock.invalid']){
    process.env.EXPO_PUBLIC_API_URL=url
    calls.length=0
    await search('Iron Ore')
    assert.equal(calls.length,0)
    assert.match(text(ui.root),/API|URL|endereço/i)
    console.log('PASS URL rejeitada',JSON.stringify(url))
  }
  await act(()=>ui.unmount())
}
run().catch(e=>{console.error(e);process.exitCode=1})
