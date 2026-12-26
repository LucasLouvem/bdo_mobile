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
const Screen=load('MarketScreen.tsx').default
process.env.EXPO_PUBLIC_API_URL='https://mock.invalid/'
let lastUrl, reply, calls=0, ui
global.fetch=(url)=>new Promise(resolve=>{
  calls++
  lastUrl=url
  reply=(body,status=200)=>resolve(Response.json(body,{status}))
})
const props=name=>ui.root.findByType(name).props
const text=()=>ui.root.findAllByType('Text').map(t=>t.children.join('')).join(' ')
async function submit(id) {
  await act(()=>props('TextInput').onChangeText(id))
  await act(()=>{void props('Pressable').onPress()})
}
async function run(){
  await act(()=>{ui=create(React.createElement(Screen))})
  assert.match(text(),/Mercado Central.*Consultar/)
  for(const id of ['', '0','abc','2147483648']){
    await submit(id)
    assert.match(text(),/Digite um ID válido/)
    assert.equal(calls,0)
    console.log('PASS rejeição local',JSON.stringify(id))
  }
  const row=require('./qa001/arsha.json')
  const item={id:16001,name:'Pedra Negra',region:'SA',enhancements:[{...row,lastSoldAt:'2026-12-26T15:39:16Z'}]}
  for(const error of [false,true,false]){
    await submit(error?'999999999':'16001')
    assert.equal(lastUrl,'https://mock.invalid/market/'+(error?'999999999':'16001'))
    assert.equal(props('Pressable').disabled,true)
    assert.equal(props('TextInput').editable,false)
    assert.doesNotMatch(text(),/Pedra Negra|Nenhum item/)
    await act(async()=>error?reply({error:{code:'ITEM_NOT_FOUND'}},404):reply(item))
    assert.match(text(),error?/Nenhum item com esse ID/:/Pedra Negra.*ID 16001.*129\.000.*167\.772/)
    assert.equal(props('Pressable').disabled,false)
    console.log('PASS',text())
  }
  const failures=[]
  for(const url of ['', 'sem-protocolo', 'https://', 'ftp://mock.invalid']){
    process.env.EXPO_PUBLIC_API_URL=url
    const before=calls
    await submit('16001')
    if(calls!==before){
      failures.push('fetch chamado para '+JSON.stringify(url))
      await act(async()=>reply(item))
      continue
    }
    assert.match(text(),/API|URL|endereço/i)
    assert.doesNotMatch(text(),/Pedra Negra/)
    assert.equal(props('Pressable').disabled,false)
    console.log('PASS URL rejeitada',JSON.stringify(url))
  }
  await act(()=>ui.unmount())
  assert.deepEqual(failures,[])
}
run().catch(e=>{console.error(e);process.exitCode=1})
