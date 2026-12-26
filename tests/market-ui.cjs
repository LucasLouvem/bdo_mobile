// NODE_PATH apontando para React e react-test-renderer da mesma versão do app.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const {fromApp, simulate, routes, SRC} = require('./app-runtime.cjs')
const React = fromApp('react')
const {create, act} = fromApp('react-test-renderer')
global.IS_REACT_ACT_ENVIRONMENT = true
// Nenhum teste abre conexão. O registro reprova a suíte mesmo se o app engolir a falha.
const sockets=[], realFetch=global.fetch
require('node:net').Socket.prototype.connect=function(...args){
  sockets.push(args.flat().map(a=>a?.host??a?.path).find(Boolean)??'desconhecido')
  throw new Error('Rede bloqueada nos testes')
}
const backHandlers=new Set(), focused=[]
const native = {StyleSheet:{create:x=>x}, Keyboard:{dismiss(){}}, Platform:{OS:'android'},
  AccessibilityInfo:{sendAccessibilityEvent(node,event){focused.push(event)}},
  Modal({visible,onShow,children,...props}){
    React.useEffect(()=>{if(visible) onShow?.()},[visible])
    return visible?React.createElement('Modal',props,children):null
  },
  BackHandler:{addEventListener(name,handler){
    backHandlers.add(handler)
    return {remove(){backHandlers.delete(handler)}}
  }}}
for (const name of 'ActivityIndicator Image Pressable ScrollView Text TextInput View SafeAreaView'.split(' ')) native[name]=name
// Renderiza todas as linhas no teste de componente, sem simular virtualização.
// Montagens e rolagens por lista: remontar ou rolar ao voltar perderia a posição.
const lists={mounts:{},scrolls:[]}
native.FlatList = function FlatList({
  data = [], renderItem, keyExtractor, ListHeaderComponent, ListEmptyComponent, ListFooterComponent,
  testID, onEndReached, ref
}) {
  React.useEffect(()=>{lists.mounts[testID]=(lists.mounts[testID]??0)+1},[testID])
  React.useImperativeHandle(ref,()=>({scrollToOffset({offset}){lists.scrolls.push([testID,offset])}}))
  const slot = part => typeof part === 'function' ? React.createElement(part) : part
  const rows = data.map((item,index) => React.createElement(
    React.Fragment, {key:keyExtractor?.(item,index) ?? item.id ?? index},
    renderItem({item,index})
  ))
  return React.createElement('FlatList', {testID,onEndReached}, slot(ListHeaderComponent),
    rows.length ? rows : slot(ListEmptyComponent), slot(ListFooterComponent))
}
// Como no aparelho, a pilha nativa só mostra a tela de cima; as outras continuam montadas.
function ScreenStack({children}) {
  const screens=React.Children.toArray(children)
  return screens.map((screen,index)=>React.createElement('View',
    {key:screen.key,'aria-hidden':index<screens.length-1},screen))
}
const part=type=>({children})=>React.createElement(type,null,children)
Object.assign(native,{
  StyleSheet:{create:x=>x,flatten:x=>Object.assign({},...[x].flat(9).filter(Boolean)),absoluteFill:{}},
  Platform:{OS:'android',Version:35,select:o=>o.android??o.native??o.default},
  Animated:{View:'View',Text:'Text',Value:class{setValue(){} interpolate(){return 0}},createAnimatedComponent:x=>x,event(){},add(){},timing:()=>({start(){}})},
  Linking:{addEventListener:()=>({remove(){}}),getInitialURL:async()=>null,openURL:async()=>{}},
  Dimensions:{get:()=>({width:390,height:844,scale:2,fontScale:1}),addEventListener:()=>({remove(){}})},
  NativeComponentRegistry:{get:name=>name},
  StatusBar:{currentHeight:0}, useAnimatedValue:value=>React.useState(()=>new native.Animated.Value(value))[0],
  AppRegistry:{registerComponent(){}}, processColor:x=>x, UIManager:{}, NativeModules:{},
  I18nManager:{getConstants:()=>({isRTL:false}),isRTL:false}, PixelRatio:{get:()=>2},
  useColorScheme:()=>'dark', useWindowDimensions:()=>({width:390,height:844,scale:2,fontScale:1}),
})
const insets={top:0,right:0,bottom:0,left:0}, frame={x:0,y:0,width:390,height:844}
simulate({
  'react-native':native,
  'react-native-safe-area-context':{SafeAreaView:'SafeAreaView',SafeAreaProvider:part(React.Fragment),
    SafeAreaInsetsContext:React.createContext(insets),SafeAreaFrameContext:React.createContext(frame),
    initialWindowMetrics:{insets,frame},useSafeAreaInsets:()=>insets,useSafeAreaFrame:()=>frame},
  'react-native-screens':{ScreenStack,ScreenStackItem:part('View'),Screen:part('View'),featureFlags:{experiment:{},stable:{}},
    compatibilityFlags:{},enableScreens(){},isSearchBarAvailableForCurrentPlatform:false},
  'expo-glass-effect':{isLiquidGlassAvailable:()=>false},
  'expo-linking':{createURL:x=>x,unwrapDevLaunchURL:x=>x,addEventListener:()=>({remove(){}}),getLinkingURL:()=>null,parse:()=>({}),openURL:async()=>{}},
  'expo-constants':{default:{expoConfig:{},executionEnvironment:'standalone'}},
  'expo-modules-core':{}, 'expo-status-bar':{StatusBar:()=>null},
  expo:{Platform:native.Platform,requireOptionalNativeModule:()=>null,requireNativeModule:()=>({}),requireNativeView:name=>name,addGlobalDomEventListener:()=>()=>{},registerRootComponent(){},isRunningInExpoGo:()=>false},
})
global.requestAnimationFrame=run=>setTimeout(run,0)
global.cancelAnimationFrame=clearTimeout
global.__DEV__=false
process.env.NODE_ENV='test'
process.env.EXPO_OS='android'
const {ExpoRoot}=fromApp('expo-router/build/ExpoRoot')
/** O app inteiro, aberto em um endereço. */
const Screen=({address='/'})=>React.createElement(ExpoRoot,{context:routes(),location:address})
process.env.EXPO_PUBLIC_API_URL='https://mock.invalid/'
const iron={id:4001,name:'Minério de Ferro',nameEn:'Iron Ore',iconUrl:null}
const detail={...iron,region:'SA',enhancements:[{
  sid:0,minEnhance:0,maxEnhance:0,basePrice:129000,currentStock:167772,
  totalTrades:200000,priceMin:120000,priceMax:300000,lastSoldPrice:null,lastSoldAt:null
}]}
const dagger={id:694127,name:'Adaga Tuvala',nameEn:'Tuvala Dagger'}
const info={...dagger,description:'Uma adaga forjada para aventureiros de temporada.',
  category:'Arma secundária',iconUrl:'https://mock.invalid/adaga.png',
  stats:{PA:'4–6',PD:'4',Precisão:'1',Evasão:'2','Redução de dano':'2',Peso:'5'},classes:['Caçadora','Mago','Bruxa'],sourceUrl:'https://mock.invalid/adaga'}
let iconUrl=info.iconUrl, marketStatus=404
const calls=[]
const empty='zzzinexistenteqaquatro'
global.fetch=async url=>{
  const target=new URL(url)
  calls.push(target)
  if(/\/recipes$/.test(target.pathname)) return Response.json([])
  if(target.pathname==='/browse') return Response.json(home()[1])
  if(target.pathname==='/categories') return Response.json(CATEGORIES[1])
  if(target.pathname==='/items/4001') return Response.json({...iron,category:null,description:null,stats:{},classes:[],sourceUrl:null})
  if(target.pathname==='/items/694127') return Response.json({...info,iconUrl})
  if(target.pathname==='/market/694127')
    return Response.json((marketStatus===404?NOT_TRADED:fail('UPSTREAM_UNAVAILABLE',marketStatus))[1],{status:marketStatus})
  if(target.pathname==='/search' && target.searchParams.get('q')===dagger.name)
    return Response.json([{...dagger,iconUrl}])
  if(target.pathname==='/search')
    return Response.json(target.searchParams.get('q')===empty?[]:[iron])
  if(target.pathname==='/market/4001') return Response.json(detail)
  return Response.json({}, {status:404})
}
let ui
// As telas de baixo continuam montadas, mas ocultas. O usuário só percebe a de cima.
// Com um modal aberto, só ele é alcançável.
const modals=()=>ui.root.findAll(n=>n.type==='Modal')
const inside=(node,type)=>{for(let n=node;n;n=n.parent) if(n.type===type) return true; return false}
const isShown=node=>{
  if(modals().length&&node!==ui.root) return inside(node,'Modal')
  for(let n=node;n;n=n.parent) if(n.props?.['aria-hidden']) return false
  return true
}
const fail=(type,statusCode,message='Mensagem da API.',action='Ação da API.')=>[statusCode,{type,message,action,statusCode}]
const NOT_TRADED=fail('ITEM_NOT_FOUND',404,'Este item não é negociado no Mercado Central.','Veja a ficha.')
const all=(type,node=ui.root)=>node.findAllByType(type).filter(isShown)
const text=node=>all('Text',node).map(t=>t.children.join('')).join(' ')
const home=(items=[],total=items.length)=>[200,{total,items}]
const CATEGORIES=[200,[{key:'todos',name:'Todos',subs:[]},
  {key:'materiais',name:'Materiais',subs:[{key:'minerios',name:'Minérios'}]},{key:'culinaria',name:'Culinária',subs:[]}]]
function noIds(){
  const labels=ui.root.findAll(n=>typeof n.type==='string'&&isShown(n))
    .flatMap(n=>[n.props.placeholder,n.props.accessibilityLabel])
  assert.doesNotMatch([text(ui.root),...labels].join(' '),/\bIDs?\b|\b(?:4001|694127|695127)\b/i)
}
async function tap(pattern){
  const button=all('Pressable').find(b=>pattern.test(text(b)))
  assert.ok(button,'Botão ausente: '+pattern+' em '+text(ui.root))
  await act(async()=>{await button.props.onPress()})
}
async function search(query){
  await act(()=>ui.root.findByType('TextInput').props.onChangeText(query))
  await tap(/Buscar/i)
  noIds()
}
async function run(){
  await act(async()=>{ui=create(React.createElement(Screen),{createNodeMock:({type})=>({type,measure(){}})})})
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
    assert.deepEqual(calls.map(c=>c.pathname).sort(),['/items/4001','/items/4001/recipes','/items/4001/sources','/market/4001','/search'])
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
    await tap(/^Entendi$/)
    console.log('PASS URL rejeitada',JSON.stringify(url))
  }
  await act(()=>ui.unmount())
}
const {test}=require('node:test')
test('Busca, mercado, lista vazia e validação de URL',run)

// Consultas feitas ao abrir, à parte das demais.
const opened=[]
const {navigationRef}=fromApp('expo-router/build/global-state/navigationRef')
const {getRouteInfoFromState}=fromApp('expo-router/build/global-state/getRouteInfoFromState')
const currentAddress=()=>getRouteInfoFromState(navigationRef.getRootState()).pathnameWithParams
async function mount(t,address='/'){
  process.env.EXPO_PUBLIC_API_URL='https://mock.invalid/'
  calls.length=0
  lists.mounts={}
  lists.scrolls=[]
  await act(async()=>{ui=create(React.createElement(Screen,{address}),{createNodeMock:({type})=>({type,measure(){}})})})
  t.after(async()=>{await act(()=>ui.unmount())})
  opened.length=0
  opened.push(...calls.splice(0))
  noIds()
}
function noTutorial(){
  assert.doesNotMatch(text(ui.root),/Consulte preços e estoque|Toque em um|Digite o nome|Como usar/i)
}
test('Busca sem tutorial',async t=>{
  await mount(t)
  noTutorial()
  await search(dagger.name)
  noTutorial()
})
test('Exemplo de nome no campo',async t=>{
  await mount(t)
  assert.equal(ui.root.findByType('TextInput').props.placeholder,'Adaga Tuvala')
})
for(const [icon,status] of [[info.iconUrl,404],[null,404],[info.iconUrl,502]]){
test('Adaga Tuvala com mercado '+status+' e '+(icon?'imagem':'ícone ausente'),async t=>{
  iconUrl=icon
  marketStatus=status
  await mount(t)
  await search(dagger.name)
  assert.deepEqual(calls.map(c=>c.pathname),['/search'])
  const thumbnail=all('Image').some(image=>image.props.source?.uri===icon)
  await tap(/Adaga Tuvala/)
  noIds()
  const shown=text(ui.root)
  assert.match(shown,/Adaga Tuvala/)
  assert.doesNotMatch(shown,/Preço base|pratas|Em estoque/i)
  assert.deepEqual(calls.slice(1).map(c=>c.pathname).sort(),['/items/694127','/items/694127/recipes','/items/694127/sources','/market/694127'])
  assert.ok(shown.includes(info.description),shown)
  for(const name of info.classes) assert.ok(shown.includes(name),shown)
  assert.match(shown,/\bPA\b\s*:?\s*4\s*[-–]\s*6/)
  assert.match(shown,/\bPD\b\s*:?\s*4\b/)
  const images=all('Image')
  if(icon) {
    assert.ok(thumbnail,'Miniatura ausente na busca')
    assert.ok(images.some(image=>image.props.source?.uri===icon))
  }
  else assert.equal(images.length,0)
  await tap(/^Voltar/i)
  assert.match(text(ui.root),/Adaga Tuvala/)
  noIds()
})
}

test('Ficha visível enquanto o mercado ainda aguarda resposta',async t=>{
  iconUrl=info.iconUrl
  await mount(t)
  await search(dagger.name)
  const original=global.fetch
  let release
  const pending=new Promise(resolve=>{release=resolve})
  global.fetch=async url=>{
    if(new URL(url).pathname==='/market/694127'){
      calls.push(new URL(url))
      return pending
    }
    return original(url)
  }
  try{
    const button=all('Pressable').find(b=>text(b).includes(dagger.name))
    await act(async()=>{void button.props.onPress()})
    assert.deepEqual(calls.slice(1).map(c=>c.pathname).sort(),['/items/694127','/items/694127/recipes','/items/694127/sources','/market/694127'])
    assert.ok(text(ui.root).includes(info.description))
    noIds()
  }finally{
    global.fetch=original
    await act(async()=>{release(Response.json(NOT_TRADED[1],{status:404}))})
  }
})

// Ficha, receita e navegação entre ingredientes. IDs de cinco dígitos não se confundem com valores.
const BRONZE=54067, COPPER=54057, ORE=54003, ids=/\b5(?:4067|4057|4003|4099)\b/
const names={[BRONZE]:['Barra de Bronze','Bronze Ingot'],[COPPER]:['Fragmento do Cobre','Copper Shard'],[ORE]:['Minério de Cobre','Copper Ore']}
const row=id=>({id,name:names[id][0],nameEn:names[id][1],iconUrl:null})
const recipe=(id,...ingredients)=>({ids:[id+'-0'],type:'HEAT',station:null,ingredients})
const uses=(id,quantity)=>({...row(id),quantity})
const facts=id=>({...row(id),category:'Material',description:null,stats:{Peso:names[id][1].length+' LT'},classes:[],sourceUrl:null,versions:1})
// Cada rota devolve [status, corpo] ou uma promessa disso.
function world(t,overrides={}){
  const routes={'/search':[200,[row(BRONZE)]],'/browse':home(),'/categories':CATEGORIES}
  for(const id of [BRONZE,COPPER,ORE]){
    routes['/items/'+id]=[200,facts(id)]
    routes['/market/'+id]=NOT_TRADED
  }
  routes[`/items/${BRONZE}/recipes`]=[200,[recipe(BRONZE,uses(COPPER,5))]]
  routes[`/items/${COPPER}/recipes`]=[200,[recipe(COPPER,uses(ORE,7))]]
  // Ciclo: o minério leva de volta à barra.
  routes[`/items/${ORE}/recipes`]=[200,[recipe(ORE,uses(BRONZE,1))]]
  Object.assign(routes,overrides)
  const original=global.fetch
  global.fetch=async url=>{
    const {pathname,search}=new URL(url)
    calls.push(new URL(url))
    const [status,body,headers]=await (routes[pathname+search]??routes[pathname]??[404,{}])
    return Response.json(body,{status,headers})
  }
  t.after(()=>{global.fetch=original})
  return routes
}
const later=()=>{let release; const wait=new Promise(resolve=>{release=resolve}); return [wait,release]}
const shown=()=>text(ui.root)
const title=()=>all('Text').filter(n=>n.props.accessibilityRole==='header'&&n.children.join('')!=='Mercado Central')[0].children.join('')
async function openBronze(t,overrides){
  const routes=world(t,overrides)
  await mount(t)
  await search('Bronze')
  await tap(/Barra de Bronze/)
  return routes
}
function noIdsHere(){
  noIds()
  const labels=ui.root.findAll(n=>typeof n.type==='string').map(n=>n.props.accessibilityLabel)
  assert.doesNotMatch([shown(),...labels].join(' '),ids)
}

test('Ingrediente abre a própria ficha e Voltar percorre cada nível, mesmo em ciclo',async t=>{
  await openBronze(t)
  assert.match(shown(),/Receita.*Aquecimento.*Fragmento do Cobre.*Copper Shard.*5/)
  noIdsHere()
  const path=[[/Fragmento do Cobre/,'Fragmento do Cobre',/Minério de Cobre/],
    [/Minério de Cobre/,'Minério de Cobre',/Barra de Bronze/],
    [/Barra de Bronze/,'Barra de Bronze',/Fragmento do Cobre/]]
  for(const [ingredient,name,next] of path){
    await tap(ingredient)
    assert.equal(title(),name)
    assert.match(shown(),next)
    noIdsHere()
  }
  calls.length=0
  for(const name of ['Minério de Cobre','Fragmento do Cobre','Barra de Bronze']){
    await tap(/^Voltar/)
    assert.equal(title(),name)
  }
  await tap(/^Voltar/)
  assert.match(shown(),/1 item/)
  assert.equal(calls.length,0,'Voltar não consulta de novo')
})

test('Botão voltar do Android sobe um nível e, na tela inicial, fica com o sistema',async t=>{
  await openBronze(t)
  await tap(/Fragmento do Cobre/)
  const back=async()=>{let handled; await act(async()=>{handled=[...backHandlers].some(h=>h())}); return handled}
  assert.equal(await back(),true)
  assert.equal(title(),'Barra de Bronze')
  assert.equal(await back(),true)
  assert.match(shown(),/1 item/)
  assert.equal(await back(),true)
  assert.doesNotMatch(shown(),/1 item/)
  assert.equal(await back(),false)
})

test('Falha da receita não derruba a ficha e pode ser repetida',async t=>{
  const path=`/items/${BRONZE}/recipes`
  const routes=await openBronze(t,{[path]:fail('UPSTREAM_TIMEOUT',504)})
  assert.match(shown(),/12 LT.*Receita indisponível/)
  assert.doesNotMatch(shown(),/não tem receita/i)
  routes[path]=[200,[recipe(BRONZE,uses(COPPER,5))]]
  await tap(/Tentar de novo/)
  assert.match(shown(),/Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/Receita indisponível/)
})

test('Receita aparece com ficha e mercado fora do ar',async t=>{
  const down=fail('UPSTREAM_UNAVAILABLE',502)
  await openBronze(t,{[`/items/${BRONZE}`]:down,[`/market/${BRONZE}`]:down})
  assert.match(shown(),/Detalhes do item indisponíveis.*Fragmento do Cobre/)
})

test('Item sem receita',async t=>{
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[]]})
  assert.match(shown(),/não tem receita/i)
})

test('Resposta atrasada fica na ficha que a pediu',async t=>{
  const [info,releaseInfo]=later(), [market,releaseMarket]=later(), [slow,releaseRecipe]=later()
  await openBronze(t,{[`/items/${BRONZE}`]:info,[`/market/${BRONZE}`]:market,[`/items/${COPPER}/recipes`]:slow})
  await tap(/Fragmento do Cobre/)
  await act(async()=>{
    releaseInfo([200,facts(BRONZE)])
    releaseMarket([200,{...detail,id:BRONZE}])
  })
  assert.equal(title(),'Fragmento do Cobre')
  assert.doesNotMatch(shown(),/129\.000|Bronze Ingot/)
  await tap(/^Voltar/)
  await act(async()=>{releaseRecipe([200,[recipe(COPPER,uses(ORE,7))]])})
  assert.equal(title(),'Barra de Bronze')
  assert.match(shown(),/129\.000/)
  assert.doesNotMatch(shown(),/Minério de Cobre/)
})

test('Ingrediente que não é item aparece, mas não abre ficha',async t=>{
  const group={id:null,name:'Any Ore',nameEn:'Any Ore',iconUrl:null,quantity:2}
  const unnamed={id:54099,name:null,nameEn:null,iconUrl:null,quantity:3}
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,group,unnamed)]]})
  assert.match(shown(),/Any Ore.*Item sem nome/)
  assert.ok(!all('Pressable').some(b=>/Any Ore/.test(text(b))))
  noIdsHere()
})

test('Muitas receitas ficam recolhidas',async t=>{
  const many=Array.from({length:25},(_,n)=>({...recipe(BRONZE,uses(COPPER,n+100)),ids:['r'+n]}))
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,many]})
  const count=()=>all('Pressable').filter(b=>/Fragmento do Cobre/.test(text(b))).length
  assert.equal(count(),3)
  await tap(/Mostrar todas as 25 receitas/)
  assert.equal(count(),25)
})

test('Versões mostram só diferenças reais',async t=>{
  const other=over=>({...facts(BRONZE),tradable:false,sourceUrl:'https://mock.invalid/x',...over})
  const page=[200,{total:12,versions:[other({id:1}),other({id:2,stats:{Peso:'99 LT'}}),other({id:3,stats:{},sourceUrl:null}),
    // Registro que existe na fonte, mas vazio.
    other({id:5,stats:{},category:null})]}]
  const path=`/items/${BRONZE}/versions?offset=`
  await openBronze(t,{[`/items/${BRONZE}`]:[200,{...facts(BRONZE),versions:13}],[path+0]:page,
    [path+4]:[200,{total:12,versions:[other({id:4,category:'Consumível'})]}]})
  assert.ok(!calls.some(c=>/versions/.test(c.pathname)),'versões só sob demanda')
  await tap(/Outras versões \(12\)/)
  assert.match(shown(),/Mesmos dados desta ficha.*99 LT.*Sem detalhes na fonte.*Sem detalhes na fonte/)
  assert.doesNotMatch(shown(),/Não informado/)
  assert.doesNotMatch(shown(),/antig|temporada/i)
  await tap(/Mostrar mais versões/)
  assert.match(shown(),/Categoria.*Consumível/)
  noIdsHere()
})

test('Ícone padrão sem imagem e quando a imagem falha',async t=>{
  const icons=()=>ui.root.findAll(n=>n.type==='View'&&n.props.testID==='icone-padrao'&&isShown(n)).length
  world(t,{'/search':[200,[row(BRONZE),{...row(COPPER),iconUrl:'https://mock.invalid/x.png'}]]})
  await mount(t)
  await search('Bronze')
  assert.equal(icons(),1)
  await act(async()=>all('Image')[0].props.onError())
  assert.equal(icons(),2)
})

test('App não grava nada no aparelho',()=>{
  const root=__dirname+'/../mobile/'
  const {dependencies}=JSON.parse(fs.readFileSync(root+'package.json','utf8'))
  const storage=/async-?storage|secure-?store|expo-sqlite|expo-file-system|mmkv|realm|localStorage|sessionStorage|indexedDB|document\.cookie/i
  assert.deepEqual(Object.keys(dependencies).filter(name=>storage.test(name)),[])
  const files=fs.readdirSync(root+'src',{recursive:true}).filter(f=>/\.[jt]sx?$/.test(f)).map(f=>'src/'+f)
  for(const file of files) assert.doesNotMatch(fs.readFileSync(root+file,'utf8'),storage,file)
})

test('Oficina sem nome em português comprovado fica só como Oficina',async t=>{
  const workshop={...recipe(BRONZE,uses(COPPER,5)),type:'HOUSE',station:'Mineral Workshop'}
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[workshop]]})
  assert.match(shown(),/Oficina.*Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/Workshop/)
})

test('Cada tipo de fabricação tem nome em português',async t=>{
  const labels={HOUSE:'Oficina',HEAT:'Aquecimento',SIMPLE_ALCHEMY:'Alquimia Simples',COOK:'Culinária',
    ALCHEMY:'Alquimia',CRAFT:'Fabricação',DRY:'Desidratação',GRIND:'Moagem',SIMPLE_COOK:'Culinária Simples',
    FIREWOOD:'Corte de Madeira',SHAKE:'Agitação',GUILD:'Fabricação da Guilda',THINNING:'Diluição',
    ROYALGIFT_COOK:'Culinária Imperial',ROYALGIFT_ALCHEMY:'Alquimia Imperial',NEW_TYPE:'Produção'}
  const recipes=Object.keys(labels).map(type=>({...recipe(BRONZE,uses(COPPER,1)),ids:[type],type}))
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,recipes]})
  await tap(/Mostrar todas/)
  const titles=all('Text').map(n=>n.children.join(''))
  for(const [type,label] of Object.entries(labels)){
    assert.ok(titles.includes(label),type)
    assert.ok(!titles.includes(type),type)
  }
})

// A barra faz o papel do principal, e o cobre, o do subproduto.
const pair=()=>({
  [`/items/${BRONZE}`]:[200,{...facts(BRONZE),hasByproducts:true}],
  [`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,uses(ORE,4))]],
  [`/items/${BRONZE}/byproducts`]:[200,[row(COPPER)]],
  [`/items/${COPPER}/recipes`]:[200,[{...recipe(COPPER,uses(ORE,4)),byproductOf:row(BRONZE)},
    {...recipe(COPPER,uses(ORE,9)),ids:['comum'],type:'GRIND',byproductOf:null}]],
})

test('Principal e subproduto se abrem na mesma pilha, em ciclo',async t=>{
  await openBronze(t,pair())
  assert.match(shown(),/Subprodutos.*Fragmento do Cobre/)
  await tap(/^Fragmento do Cobre/)
  assert.equal(title(),'Fragmento do Cobre')
  assert.equal(shown().match(/Subproduto de Barra de Bronze/g).length,1)
  assert.doesNotMatch(shown(),/Subprodutos/)
  assert.match(shown(),/Subproduto de Barra de Bronze.*Minério de Cobre.*Moagem.*Minério de Cobre/)
  noIdsHere()
  await tap(/^Subproduto de Barra de Bronze/)
  assert.equal(title(),'Barra de Bronze')
  calls.length=0
  for(const name of ['Fragmento do Cobre','Barra de Bronze']){
    await tap(/^Voltar/)
    assert.equal(title(),name)
  }
  await tap(/^Voltar/)
  assert.match(shown(),/1 item/)
  assert.equal(calls.length,0)
})

test('Sem subproduto não há seção nem consulta',async t=>{
  await openBronze(t)
  assert.doesNotMatch(shown(),/Subproduto/)
  assert.ok(!calls.some(c=>/byproducts/.test(c.pathname)))
})

test('Falha nos subprodutos não derruba o resto e pode ser repetida',async t=>{
  const routes=pair(), path=`/items/${BRONZE}/byproducts`, ready=routes[path]
  routes[path]=fail('UPSTREAM_UNAVAILABLE',502)
  const live=await openBronze(t,routes)
  assert.match(shown(),/12 LT.*Receita.*Minério de Cobre.*Subprodutos indisponíveis.*Mercado/)
  live[path]=ready
  await tap(/Tentar de novo/)
  assert.match(shown(),/Subprodutos.*Fragmento do Cobre/)
})

test('Principal que não é item aparece, mas não abre ficha',async t=>{
  const group={id:null,name:'Any Elixir',nameEn:'Any Elixir',iconUrl:null}
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[{...recipe(BRONZE,uses(COPPER,1)),byproductOf:group}]]})
  assert.match(shown(),/Subproduto de Any Elixir/)
  assert.ok(!all('Pressable').some(b=>/Any Elixir/.test(text(b))))
})

// Tela inicial com categorias.
const tabs=()=>all('Pressable').filter(b=>b.props.role==='tab')
const selected=()=>tabs().filter(b=>b.props['aria-selected']).map(b=>text(b))
const endReached=()=>act(async()=>{const [list]=all('FlatList'); await list.props.onEndReached()})
const stone=n=>({id:59000+n,name:'Pedra '+n,nameEn:'Stone '+n,iconUrl:null})
const stones=(from,count)=>Array.from({length:count},(_,n)=>stone(from+n))
const type=value=>act(async()=>ui.root.findByType('TextInput').props.onChangeText(value))
const queries=()=>calls.map(c=>c.pathname+c.search)

test('Abre preenchida com os mais vendidos de Todos',async t=>{
  world(t,{'/browse':home([row(BRONZE),row(COPPER)])})
  await mount(t)
  assert.deepEqual(opened.map(c=>c.pathname).sort(),['/browse','/categories'])
  assert.equal(opened.find(c=>c.pathname==='/browse').search,'?category=todos&offset=0')
  assert.deepEqual(selected(),['Todos'])
  assert.match(shown(),/Todos Materiais Culinária.*Mais vendidos.*Barra de Bronze.*Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/em alta/i)
  noIdsHere()
  for(const tab of tabs()){
    const style=typeof tab.props.style==='function'?tab.props.style({pressed:false}):tab.props.style
    assert.ok(Object.assign({},...[style].flat(9).filter(Boolean)).minHeight>=48)
  }
})

test('Categoria e subfiltro trocam a lista; resposta atrasada da anterior é ignorada',async t=>{
  const [slow,release]=later()
  world(t,{'/browse?category=materiais&offset=0':slow,'/browse?category=culinaria&offset=0':home([row(ORE)]),
    '/browse?category=materiais&sub=minerios&offset=0':home([row(COPPER)])})
  await mount(t)
  await tap(/^Materiais$/)
  await tap(/^Culinária$/)
  await act(async()=>{release(home([row(BRONZE)]))})
  assert.match(shown(),/Minério de Cobre/)
  assert.doesNotMatch(shown(),/Barra de Bronze/)
  assert.deepEqual(selected(),['Culinária'])
  assert.deepEqual(lists.scrolls.at(-1),['categorias',0])
  await tap(/^Materiais$/)
  assert.deepEqual(selected(),['Materiais','Tudo'])
  assert.match(shown(),/Barra de Bronze/)
  await tap(/^Minérios$/)
  assert.deepEqual(selected(),['Materiais','Minérios'])
  assert.match(shown(),/Fragmento do Cobre/)
})

test('Rolar carrega as próximas páginas sem repetir item',async t=>{
  const [second,release]=later()
  // A lista mudou entre as páginas: o último item da primeira reaparece na segunda.
  world(t,{'/browse':home(stones(1,30),60),'/browse?category=todos&offset=30':second})
  await mount(t)
  await endReached()
  await endReached()
  assert.deepEqual(queries(),['/browse?category=todos&offset=30'],'uma consulta por página')
  await act(async()=>{release(home(stones(30,30),60))})
  assert.equal(all('Pressable').filter(b=>/^Pedra/.test(text(b))).length,59)
  assert.match(shown(),/Fim da lista/)
  await endReached()
  assert.equal(calls.length,1)
})

test('Buscar troca a lista e limpar volta à categoria, sem consultar de novo',async t=>{
  world(t,{'/browse?category=culinaria&offset=0':home([row(ORE)])})
  await mount(t)
  await tap(/^Culinária$/)
  await search('Bronze')
  assert.match(shown(),/1 item.*Barra de Bronze/)
  assert.doesNotMatch(shown(),/Minério de Cobre|Mais vendidos/)
  calls.length=0
  await tap(/^Limpar$/)
  assert.equal(ui.root.findByType('TextInput').props.value,'')
  assert.deepEqual(selected(),['Culinária'])
  assert.match(shown(),/Minério de Cobre/)
  await search('Bronze')
  await type('')
  assert.match(shown(),/Minério de Cobre/)
  assert.deepEqual(queries(),['/search?q=Bronze'])
  assert.equal(lists.mounts.categorias,1)
})

test('Abrir e voltar mantém a lista montada e a rolagem, na categoria e na busca',async t=>{
  world(t,{'/browse':home([...stones(1,29),row(BRONZE)],60),
    '/browse?category=todos&offset=30':home([...stones(31,29),row(COPPER)],60)})
  await mount(t)
  await endReached()
  lists.scrolls=[]
  await tap(/^Fragmento do Cobre/)
  await tap(/^Minério de Cobre/)
  assert.doesNotMatch(shown(),/Pedra 1\b/)
  calls.length=0
  await tap(/^Voltar/)
  await tap(/^Voltar/)
  assert.match(shown(),/Pedra 1\b.*Fragmento do Cobre/)
  await search('Bronze')
  await tap(/^Barra de Bronze/)
  await tap(/^Voltar/)
  assert.match(shown(),/1 item/)
  assert.deepEqual(lists.mounts,{categorias:1,busca:1})
  assert.deepEqual(lists.scrolls,[])
  assert.ok(!calls.some(c=>c.pathname==='/browse'))
})

test('Falha na página seguinte mantém os itens e só repete a pedido',async t=>{
  const next='/browse?category=todos&offset=30'
  const routes=world(t,{'/browse':home(stones(1,30),31),[next]:fail('UPSTREAM_TIMEOUT',504)})
  await mount(t)
  await endReached()
  await endReached()
  assert.equal(calls.length,1,'rolar não repete a consulta que falhou')
  assert.match(shown(),/Pedra 30\b.*Tentar de novo/)
  routes[next]=home(stones(31,1),31)
  await tap(/Tentar de novo/)
  assert.match(shown(),/Pedra 31\b.*Fim da lista/)
})

// Erros: modal só quando a falha impede o que a pessoa pediu.
const down=()=>fail('UPSTREAM_UNAVAILABLE',502)
const isOpen=()=>{const n=modals().length; assert.ok(n<=1,'mais de um modal'); return n===1}
const buttons=()=>all('Pressable').map(b=>text(b))

test('Lista inicial e categorias fora do ar abrem um só modal, que repete as duas',async t=>{
  const routes=world(t,{'/browse':down(),'/categories':down()})
  await mount(t)
  assert.ok(isOpen())
  assert.match(shown(),/Mensagem da API\. Ação da API\./)
  assert.deepEqual(buttons(),['Tentar de novo','Fechar'])
  assert.match(shown(),/Código: UPSTREAM_UNAVAILABLE · 502$/)
  // Nova falha: outro modal, ainda um só.
  await tap(/^Tentar de novo$/)
  assert.ok(isOpen())
  await tap(/^Fechar$/)
  assert.ok(!isOpen())
  assert.match(shown(),/Mensagem da API.*Tentar de novo/,'a tela não fica em branco')
  await search('Bronze')
  assert.match(shown(),/Barra de Bronze/)
  await tap(/^Limpar$/)
  assert.ok(!isOpen(),'a mesma falha não volta')
  routes['/browse']=home([row(ORE)])
  routes['/categories']=CATEGORIES
  await tap(/Tentar de novo/)
  assert.ok(!isOpen())
  assert.match(shown(),/Materiais.*Minério de Cobre/)
  assert.doesNotMatch(shown(),/Tentar de novo/)
})

test('Só as categorias falham: aviso no local',async t=>{
  world(t,{'/browse':home([row(ORE)]),'/categories':down()})
  await mount(t)
  assert.ok(!isOpen())
  assert.match(shown(),/Minério de Cobre.*Categorias indisponíveis.*Tentar de novo/)
})

test('Categoria que falha abre modal; ao fechar, as categorias continuam',async t=>{
  world(t,{'/browse?category=materiais&offset=0':down()})
  await mount(t)
  await tap(/^Materiais$/)
  assert.ok(isOpen())
  await tap(/^Fechar$/)
  assert.deepEqual(selected(),['Materiais','Tudo'])
  assert.match(shown(),/Mensagem da API.*Tentar de novo/)
})

test('Busca que falha abre modal, repete e mostra o resultado',async t=>{
  const routes=world(t,{'/search':fail('UPSTREAM_TIMEOUT',504)})
  await mount(t)
  await search('Bronze')
  assert.match(shown(),/^Demorou demais/)
  await tap(/^Fechar$/)
  assert.match(shown(),/Mensagem da API.*Tentar de novo/)
  routes['/search']=[200,[row(BRONZE)]]
  await tap(/Tentar de novo/)
  assert.match(shown(),/1 item.*Barra de Bronze/)
  assert.deepEqual(queries(),['/search?q=Bronze','/search?q=Bronze'])
})

test('Erro que repetir não resolve só tem Entendi',async t=>{
  world(t,{'/search':fail('INVALID_QUERY',422)})
  await mount(t)
  await search('Bronze')
  assert.deepEqual(buttons(),['Entendi'])
  await tap(/^Entendi$/)
  assert.doesNotMatch(shown(),/Tentar de novo/)
})

test('Sem conexão e resposta fora do formato',async t=>{
  world(t)
  await mount(t)
  const online=global.fetch
  const cases=[
    [()=>{throw new TypeError('Failed to fetch 10.0.0.1')},/^Sem conexão.*Código: NETWORK_ERROR$/],
    [()=>new Response('<html>Bad gateway nginx</html>',{status:502}),/^Algo deu errado.*Código: UNKNOWN_ERROR · 502$/],
    [()=>Response.json({error:{code:'X',message:'cru'}},{status:500}),/^Algo deu errado.*Código: UNKNOWN_ERROR · 500$/],
    [()=>Response.json({type:'X',message:'cru',statusCode:'500'},{status:500}),/^Algo deu errado.*UNKNOWN_ERROR/],
    [()=>Response.json({nada:'cru'}),/^Algo deu errado.*Código: INVALID_RESPONSE$/],
  ]
  for(const [answer,expected] of cases){
    global.fetch=async()=>answer()
    await search('Bronze')
    assert.match(shown(),expected)
    assert.doesNotMatch(shown(),/Failed|nginx|cru|10\.0/)
    assert.deepEqual(buttons(),['Tentar de novo','Fechar'])
    await tap(/^Fechar$/)
  }
  global.fetch=online
})

test('Prazo esgotado no aparelho',async t=>{
  world(t)
  await mount(t)
  const online=global.fetch
  t.mock.timers.enable({apis:['setTimeout']})
  global.fetch=(url,{signal})=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason)))
  await type('Bronze')
  const button=all('Pressable').find(b=>/Buscar/.test(text(b)))
  await act(async()=>{void button.props.onPress()})
  assert.ok(!isOpen())
  await act(async()=>{t.mock.timers.tick(25_000)})
  assert.match(shown(),/^Demorou demais.*Código: CLIENT_TIMEOUT$/)
  global.fetch=online
})

test('Ficha toda fora do ar abre um modal; repetir recarrega todas as partes',async t=>{
  const paths=[`/items/${BRONZE}`,`/items/${BRONZE}/recipes`,`/market/${BRONZE}`]
  const routes=await openBronze(t,Object.fromEntries(paths.map(p=>[p,down()])))
  assert.ok(isOpen())
  await tap(/^Fechar$/)
  assert.equal(title(),'Barra de Bronze')
  assert.match(shown(),/Detalhes do item indisponíveis.*Receita indisponível.*Mensagem da API/)
  await tap(/^Voltar/)
  await tap(/Barra de Bronze/)
  assert.ok(isOpen(),'abrir de novo é outro pedido')
  Object.assign(routes,{[paths[0]]:[200,facts(BRONZE)],[paths[1]]:[200,[]],[paths[2]]:NOT_TRADED})
  await tap(/^Tentar de novo$/)
  assert.ok(!isOpen())
  assert.match(shown(),/12 LT.*não tem receita.*não é negociado/)
  assert.doesNotMatch(shown(),/Tentar de novo/)
})

test('Falha só no mercado fica no local, com repetição',async t=>{
  const routes=await openBronze(t,{[`/market/${BRONZE}`]:down()})
  assert.ok(!isOpen())
  assert.match(shown(),/Fragmento do Cobre.*Mercado.*Mensagem da API.*Tentar de novo/)
  routes[`/market/${BRONZE}`]=[200,{...detail,id:BRONZE}]
  await tap(/Tentar de novo/)
  assert.match(shown(),/129\.000/)
})

test('Voltar do Android fecha só o modal',async t=>{
  await openAllDown(t)
  assert.ok(isOpen())
  await act(async()=>modals()[0].props.onRequestClose())
  assert.ok(!isOpen())
  assert.equal(title(),'Barra de Bronze')
})
async function openAllDown(t){
  await openBronze(t,{[`/items/${BRONZE}`]:down(),[`/items/${BRONZE}/recipes`]:down(),[`/market/${BRONZE}`]:down()})
}

test('Resposta atrasada de uma tela já deixada não abre modal',async t=>{
  const [browse,failBrowse]=later(), [find,failFind]=later(), [info,failInfo]=later()
  const routes=world(t,{'/browse':browse,[`/items/${BRONZE}`]:info,
    [`/items/${BRONZE}/recipes`]:down(),[`/market/${BRONZE}`]:down()})
  await mount(t)
  await search('Bronze')
  await act(async()=>{failBrowse(down())})
  assert.ok(!isOpen(),'a lista inicial falhou por baixo da busca')
  await tap(/^Barra de Bronze/)
  await tap(/^Voltar/)
  await act(async()=>{failInfo(down())})
  assert.ok(!isOpen(),'a ficha já foi fechada')
  routes['/search']=find
  await type('Outro')
  await act(async()=>{void all('Pressable').find(b=>/Buscar/.test(text(b))).props.onPress()})
  await tap(/^Limpar$/)
  await act(async()=>{failFind(down())})
  assert.ok(!isOpen())
  assert.match(shown(),/Mensagem da API.*Tentar de novo/,'o aviso da lista fica no local')
})

test('Ficha coberta que falha não abre modal ao voltar para ela',async t=>{
  const [info,failInfo]=later()
  const uses=[200,[recipe(BRONZE,{...row(COPPER),quantity:5})]]
  const routes=await openBronze(t,{[`/items/${BRONZE}`]:info,[`/items/${BRONZE}/recipes`]:uses,[`/market/${BRONZE}`]:down()})
  await tap(/^Fragmento do Cobre/)
  await act(async()=>{failInfo(down())})
  assert.ok(!isOpen())
  await tap(/^Voltar/)
  assert.ok(!isOpen())
  assert.match(shown(),/Detalhes do item indisponíveis/)
})

test('Campo vazio avisa junto ao campo, sem modal nem consulta',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t)
  await tap(/^Buscar$/)
  assert.ok(!isOpen())
  assert.equal(calls.length,0)
  assert.match(shown(),/Informe o nome de um item.*Minério de Cobre/)
  await type('B')
  assert.doesNotMatch(shown(),/Informe o nome/)
})

test('Modal acessível',async t=>{
  world(t,{'/browse':down()})
  focused.length=0
  await mount(t)
  assert.deepEqual(focused,['focus'])
  const card=ui.root.findAll(n=>n.type==='View'&&n.props.accessibilityRole==='alert'&&isShown(n))
  assert.equal(card.length,1)
  assert.equal(card[0].props.accessible,true)
  assert.ok(ui.root.findAll(n=>n.type==='View'&&n.props.accessibilityViewIsModal).some(n=>n.findAll(c=>c===card[0]).length))
  for(const button of all('Pressable')){
    const style=Object.assign({},...[button.props.style({pressed:false})].flat(9).filter(Boolean))
    assert.ok(style.minHeight>=48)
    assert.equal(button.props.accessibilityRole,'button')
  }
})

// DEV-012: opções de um ingrediente.
test('Opções do ingrediente ficam em um cartão, e cada uma abre a própria ficha',async t=>{
  const group={id:null,name:'Any Ore',nameEn:'Any Ore',iconUrl:null}
  const options={...recipe(BRONZE,{...uses(COPPER,6),alternatives:[row(ORE),group]},uses(BRONZE,2)),type:'COOK'}
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[options]]})
  assert.match(shown(),/Culinária Fragmento do Cobre Copper Shard 6× ou Minério de Cobre Copper Ore 6× ou Any Ore 6× Barra de Bronze/)
  assert.doesNotMatch(shown(),/Culinária 1/)
  assert.ok(!all('Pressable').some(b=>/Any Ore/.test(text(b))))
  noIdsHere()
  for(const name of ['Fragmento do Cobre','Minério de Cobre']){
    await tap(new RegExp('^'+name))
    assert.equal(title(),name)
    await tap(/^Voltar/)
    assert.equal(title(),'Barra de Bronze')
  }
})

test('Cartões do mesmo tipo são numerados; tipo único não',async t=>{
  const list=['COOK','HEAT','COOK'].map((type,n)=>({...recipe(BRONZE,uses(COPPER,n+1)),ids:['r'+n],type}))
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,list]})
  assert.match(shown(),/Culinária 1 .*Aquecimento Fragmento.*Culinária 2 /)
})

test('Opções fora do formato são recusadas',async t=>{
  const broken=recipe(BRONZE,{...uses(COPPER,1),alternatives:[{id:'x'}]})
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[broken]]})
  assert.match(shown(),/Receita indisponível/)
})

// DEV-013: Como conseguir.
const from=(method,total,places=[],origin=null)=>({method,total,places,origin:origin&&{name:origin,nameEn:origin+' EN'}})
const SOURCES=`/items/${BRONZE}/sources`
const placesPage=(places,total,nextOffset=null,unnamed=0)=>[200,{total,places,unnamed,nextOffset}]

test('Como conseguir vem antes da Receita, agrupado por forma',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('fishing',1,['Velia']),from('gathering',2,['Lugar A','Lugar B'],'Bétula'),
    from('gathering',0,[],'Lobo'),from('nodes',19),from('vendors',1,['Adin'])]]})
  assert.match(shown(),/12 LT.*Como conseguir Pesca Velia Coleta Bétula Bétula EN Lugar A Lugar B Lobo Lobo EN Produção em nodes Ver os 19 pontos Compra de NPC Adin .*NA\/EU.*Receita/)
  assert.doesNotMatch(shown(),/Ver todos/)
  noIdsHere()
})

test('Sem dados, ou em uma API sem a rota, a seção não aparece',async t=>{
  for(const answer of [[200,[]],fail('ROUTE_NOT_FOUND',404),fail('ITEM_NOT_FOUND',404)]){
    await openBronze(t,{[SOURCES]:answer})
    assert.doesNotMatch(shown(),/Como conseguir|Tentar de novo/)
    assert.ok(!isOpen())
    await act(async()=>ui.unmount())
  }
})

test('Ver todos carrega os lugares em páginas, sem repetir',async t=>{
  const path=`${SOURCES}/gathering?origin=B%C3%A9tula%20EN&offset=`
  const first=Array.from({length:50},(_,n)=>'Lugar '+n)
  const routes=await openBronze(t,{[SOURCES]:[200,[from('gathering',52,['Lugar 0','Lugar 1','Lugar 2'],'Bétula')]],
    [path+0]:placesPage(first,52,50),[path+50]:down()})
  assert.doesNotMatch(shown(),/Lugar 3/)
  await tap(/Ver todos \(52\)/)
  assert.equal(shown().match(/Lugar 0 /g).length,1)
  assert.match(shown(),/Lugar 49 Mostrar mais \(2 restantes\)/)
  // Falha na página seguinte: aviso no local, com o que já veio.
  await tap(/Mostrar mais \(2/)
  assert.ok(!isOpen())
  assert.match(shown(),/Lugar 49 .*Mensagem da API.*Tentar de novo/)
  routes[path+50]=placesPage(['Lugar 50','Lugar 51'],52)
  await tap(/Tentar de novo/)
  assert.match(shown(),/Lugar 50 Lugar 51/)
  assert.doesNotMatch(shown(),/Mostrar mais|Tentar de novo/)
})

test('Lugares dos nodes só a pedido, e a falha não derruba a ficha',async t=>{
  const path=`${SOURCES}/nodes?offset=0`
  const routes=await openBronze(t,{[SOURCES]:[200,[from('nodes',4)]],[path]:down()})
  assert.ok(!calls.some(c=>/sources\/nodes/.test(c.pathname)))
  await tap(/Ver os 4 pontos/)
  assert.ok(!isOpen())
  assert.match(shown(),/Mensagem da API.*Tentar de novo.*Receita.*Fragmento do Cobre/)
  routes[path]=placesPage(['Fazenda Bartali','Velia'],4,null,1)
  await tap(/Tentar de novo/)
  assert.match(shown(),/Fazenda Bartali Velia 1 ponto sem lugar informado/)
})

test('Muitas origens ficam recolhidas',async t=>{
  const many=Array.from({length:11},(_,n)=>from('gathering',1,['Lugar '+n],'Origem '+n))
  await openBronze(t,{[SOURCES]:[200,many]})
  assert.doesNotMatch(shown(),/Origem 3/)
  await tap(/Mostrar todas as 11 origens/)
  assert.match(shown(),/Origem 10/)
})

test('Falha da seção fica no local; se toda a ficha falhar, há um só modal',async t=>{
  const routes=await openBronze(t,{[SOURCES]:down()})
  assert.ok(!isOpen())
  assert.match(shown(),/Como conseguir.*indisponível.*Tentar de novo.*Receita.*Fragmento do Cobre/)
  routes[SOURCES]=[200,[from('fishing',1,['Velia'])]]
  await tap(/Tentar de novo/)
  assert.match(shown(),/Como conseguir Pesca Velia/)
  await act(async()=>ui.unmount())
  const all=await openBronze(t,{[SOURCES]:down(),[`/items/${BRONZE}`]:down(),[`/items/${BRONZE}/recipes`]:down(),[`/market/${BRONZE}`]:down()})
  assert.ok(isOpen())
  all[SOURCES]=[200,[from('fishing',1,['Velia'])]]
  await tap(/^Tentar de novo$/)
  assert.ok(!isOpen())
  assert.match(shown(),/Pesca Velia/)
})

test('Voltar conserva os lugares já abertos',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('nodes',1)]],[`${SOURCES}/nodes?offset=0`]:placesPage(['Velia'],1)})
  await tap(/Ver o ponto/)
  await tap(/^Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/Velia/)
  calls.length=0
  await tap(/^Voltar/)
  assert.match(shown(),/Produção em nodes Velia/)
  assert.equal(calls.length,0)
})

// DEV-014: imagens que faltam na receita.
const FISH=54201, WATER=54059
const plain=(id,name)=>({id,name,nameEn:name+' EN',iconUrl:null})
const uris=()=>all('Image').map(n=>n.props.source.uri)
const icon=id=>`https://mock.invalid/${id}.webp`
const iconCalls=()=>calls.filter(c=>c.pathname==='/icons').map(c=>c.searchParams.get('ids'))
const MARKET_ICON='https://mock.invalid/mercado.png'

test('Imagens que faltam na receita chegam depois, em uma só consulta',async t=>{
  const [icons,release]=later()
  await openBronze(t,{'/icons':icons,[`/items/${FISH}/recipes`]:[200,[]],
    [`/items/${BRONZE}/recipes`]:[200,[{...recipe(BRONZE,{...uses(COPPER,5),iconUrl:MARKET_ICON},
      {...plain(FISH,'Gobião'),quantity:1,alternatives:[plain(WATER,'Água')]},{...plain(FISH,'Gobião'),quantity:2},
      {id:null,name:'Grupo',nameEn:'Grupo',iconUrl:null,quantity:1}),byproductOf:row(ORE)}]]})
  assert.match(shown(),/Gobião.*Água/,'a receita não espera as imagens')
  assert.deepEqual(uris(),[MARKET_ICON])
  assert.deepEqual(iconCalls().map(ids=>ids.split(',').map(Number).sort()),[[ORE,WATER,FISH].sort()])
  await act(async()=>{release([200,{[FISH]:icon(FISH)}])})
  assert.deepEqual(uris(),[MARKET_ICON,icon(FISH),icon(FISH)])
  assert.match(shown(),/Água/,'sem imagem, fica o ícone padrão')
  noIdsHere()
  // A imagem acompanha o item ao abrir a ficha.
  await tap(/^Gobião/)
  assert.ok(uris().includes(icon(FISH)))
})

test('Falha das imagens não avisa nem abre modal',async t=>{
  for(const answer of [down(),fail('ROUTE_NOT_FOUND',404),[200,{x:1}],[200,{[FISH]:'http://inseguro'}]]){
    await openBronze(t,{'/icons':answer,[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{...plain(FISH,'Gobião'),quantity:1})]]})
    assert.ok(!isOpen())
    assert.doesNotMatch(shown(),/Tentar de novo/)
    assert.deepEqual(uris(),[])
    await act(async()=>ui.unmount())
  }
})

test('Só as receitas à mostra pedem imagens, com limite por ficha',async t=>{
  const many=Array.from({length:100},(_,n)=>({...recipe(BRONZE,{...plain(60000+n,'M'+n),quantity:1}),ids:['r'+n]}))
  await openBronze(t,{'/icons':[200,{}],[`/items/${BRONZE}/recipes`]:[200,many]})
  assert.deepEqual(iconCalls(),['60000,60001,60002'])
  await tap(/Mostrar todas as 100/)
  const asked=iconCalls().map(ids=>ids.split(','))
  assert.ok(asked.every(ids=>ids.length<=20))
  assert.equal(asked.flat().length,60)
  assert.equal(new Set(asked.flat()).size,60,'nenhum item é pedido duas vezes')
})

test('Sem nada faltando, não há consulta; a busca e a lista nunca pedem imagens',async t=>{
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{...uses(COPPER,5),iconUrl:MARKET_ICON})]]})
  assert.deepEqual(iconCalls(),[])
})

test('Imagens atrasadas não mudam outra ficha, e subprodutos também recebem',async t=>{
  const [icons,release]=later()
  await openBronze(t,{'/icons':icons,[`/items/${BRONZE}`]:[200,{...facts(BRONZE),hasByproducts:true}],
    [`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{...uses(COPPER,5),iconUrl:MARKET_ICON})]],
    [`/items/${BRONZE}/byproducts`]:[200,[plain(FISH,'Gobião')]],
    [`/items/${COPPER}/recipes`]:[200,[]]})
  assert.deepEqual(iconCalls(),[String(FISH)])
  await tap(/^Fragmento do Cobre/)
  await act(async()=>{release([200,{[FISH]:icon(FISH)}])})
  assert.ok(!uris().includes(icon(FISH)))
  await tap(/^Voltar/)
  assert.ok(uris().includes(icon(FISH)))
})

// DEV-015: busca com o catálogo ainda incompleto.
test('Busca incompleta mostra o que há, com aviso no local e repetição',async t=>{
  const routes=world(t,{'/search':[200,[row(BRONZE)],{'X-Search-Incomplete':'true'}]})
  await mount(t)
  await search('Bronze')
  assert.ok(!isOpen())
  assert.match(shown(),/1 item.*podem não aparecer.*Tentar de novo.*Barra de Bronze/)
  routes['/search']=[200,[row(BRONZE),row(COPPER)]]
  await tap(/Tentar de novo/)
  assert.match(shown(),/2 itens.*Barra de Bronze.*Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/podem não aparecer|Tentar de novo/)
  assert.deepEqual(queries(),['/search?q=Bronze','/search?q=Bronze'])
})

// DEV-016.
test('Caça mostra poucas zonas e Ver todas',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('gathering',0,[],'Lobo'),from('hunting',4,['Zona A · Nível 75','Zona B','Zona C']),from('nodes',2)]],
    [`${SOURCES}/hunting?offset=0`]:placesPage(['Zona A · Nível 75','Zona B','Zona C','Zona D · Nível 50'],4)})
  assert.match(shown(),/Coleta Lobo .*Caça Zona A · Nível 75 Zona B Zona C Ver todas \(4\) Produção em nodes/)
  await tap(/Ver todas/)
  assert.match(shown(),/Zona C Zona D · Nível 50 Produção/)
  assert.doesNotMatch(shown(),/recomendad|chance/i)
})

// DEV-017: fetch simulado em todos os testes, e nenhum soquete aberto.
// O que a troca de navegação não pode mudar no Android. Escritos antes dela, sobre a tela única.
// O sistema chama do último registrado ao primeiro, até alguém responder. Ninguém: sai do app.
const hardwareBack=async()=>{
  let handled=false
  await act(async()=>{handled=[...backHandlers].reverse().some(h=>h())})
  return handled
}
const fieldText=()=>ui.root.findByType('TextInput').props.value

test('Android: Voltar fecha uma ficha por vez, mesmo com a mesma ficha aberta duas vezes',async t=>{
  await openBronze(t)
  const path=['Fragmento do Cobre','Minério de Cobre','Barra de Bronze','Fragmento do Cobre']
  for(const name of path){
    await tap(new RegExp('^'+name))
    assert.equal(title(),name)
  }
  calls.length=0
  for(const name of ['Barra de Bronze','Minério de Cobre','Fragmento do Cobre','Barra de Bronze']){
    assert.equal(await hardwareBack(),true)
    assert.equal(title(),name)
  }
  assert.equal(await hardwareBack(),true)
  assert.match(shown(),/1 item/)
  assert.deepEqual(queries(),[],'voltar não consulta de novo')
})

test('Android: início volta na mesma posição, com filtro e páginas já carregadas',async t=>{
  world(t,{'/browse?category=materiais&sub=minerios&offset=0':home([...stones(1,29),row(BRONZE)],60),
    '/browse?category=materiais&sub=minerios&offset=30':home([...stones(31,29),row(COPPER)],60)})
  await mount(t)
  await tap(/^Materiais$/)
  await tap(/^Minérios$/)
  await endReached()
  lists.scrolls=[]
  calls.length=0
  await tap(/^Fragmento do Cobre/)
  assert.equal(await hardwareBack(),true)
  assert.deepEqual(selected(),['Materiais','Minérios'])
  assert.match(shown(),/Pedra 1\b.*Pedra 59\b.*Fragmento do Cobre/)
  assert.equal(lists.mounts.categorias,1)
  assert.deepEqual(lists.scrolls,[])
  assert.ok(!calls.some(c=>c.pathname==='/browse'))
})

test('Android: busca volta na mesma posição, com o que já foi mostrado',async t=>{
  world(t,{'/search':[200,[...stones(1,40),row(BRONZE)]]})
  await mount(t)
  await search('Pedra')
  await tap(/^Mostrar mais/)
  calls.length=0
  await tap(/^Barra de Bronze/)
  assert.equal(await hardwareBack(),true)
  assert.match(shown(),/41 itens.*Pedra 40\b.*Barra de Bronze/)
  assert.equal(fieldText(),'Pedra')
  assert.equal(lists.mounts.busca,1)
  assert.deepEqual(lists.scrolls,[])
  assert.ok(!calls.some(c=>c.pathname==='/search'))
})

test('Android: material e subproduto abrem por cima da ficha',async t=>{
  await openBronze(t,{[`/items/${BRONZE}`]:[200,{...facts(BRONZE),hasByproducts:true}],
    [`/items/${BRONZE}/byproducts`]:[200,[row(ORE)]]})
  for(const name of ['Fragmento do Cobre','Minério de Cobre']){
    await tap(new RegExp('^'+name))
    assert.equal(title(),name)
    assert.equal(await hardwareBack(),true)
    assert.equal(title(),'Barra de Bronze')
  }
})

test('Android: no início, Voltar sai do app, mesmo depois de trocar de categoria ou limpar a busca',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t)
  assert.equal(await hardwareBack(),false)
  await tap(/^Materiais$/)
  await tap(/^Minérios$/)
  await tap(/^Culinária$/)
  assert.equal(await hardwareBack(),false)
  assert.deepEqual(selected(),['Culinária'])
  await search('Bronze')
  await tap(/^Limpar$/)
  assert.equal(await hardwareBack(),false)
  await search('Bronze')
  assert.equal(await hardwareBack(),true)
  assert.equal(fieldText(),'','fechar a busca limpa o campo')
  assert.deepEqual(selected(),['Culinária'])
  assert.equal(await hardwareBack(),false)
})

test('Android: busca nova fecha as fichas e a busca anterior',async t=>{
  await openBronze(t)
  await tap(/^Fragmento do Cobre/)
  await search('Cobre')
  assert.match(shown(),/1 item/)
  assert.equal(fieldText(),'Cobre')
  assert.equal(await hardwareBack(),true)
  assert.match(shown(),/Todos Materiais/)
  assert.equal(await hardwareBack(),false)
})

test('Android: repetir a mesma busca consulta de novo, sem empilhar',async t=>{
  world(t)
  await mount(t)
  await search('Bronze')
  await search('Bronze')
  assert.deepEqual(queries(),['/search?q=Bronze','/search?q=Bronze'])
  assert.equal(await hardwareBack(),true)
  assert.equal(await hardwareBack(),false)
})

test('Android: limpar com uma ficha aberta mantém a ficha, e Voltar vai ao início',async t=>{
  await openBronze(t)
  await tap(/^Limpar$/)
  assert.equal(title(),'Barra de Bronze')
  assert.equal(fieldText(),'')
  assert.equal(await hardwareBack(),true)
  assert.match(shown(),/Todos Materiais/)
  assert.equal(await hardwareBack(),false)
})

test('Android: abrir um item do início não mexe no texto digitado',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t)
  await type('Bro')
  await tap(/^Minério de Cobre/)
  assert.equal(fieldText(),'Bro')
  assert.equal(await hardwareBack(),true)
  assert.equal(fieldText(),'Bro')
})

// Endereços: o app aberto direto em uma tela, sem histórico.
const {itemAddress,itemIdOf,categoryAddress,searchAddress}=require(SRC+'/addresses.ts')
const lost=/Página não encontrada.*Ir para o início/

test('Endereço da ficha: nome legível e identificador no fim',()=>{
  assert.equal(itemAddress({id:9418,name:'Sopa de Peixe'}),'/item/sopa-de-peixe-9418')
  assert.equal(itemAddress({id:7,name:'[Evento] Poção d’Água (P)'}),'/item/evento-pocao-d-agua-p-7')
  assert.equal(itemAddress({id:7,name:'검은별'}),'/item/7')
  for(const [address,id] of [['sopa-de-peixe-9418',9418],['nome-antigo-9418',9418],['9418',9418],['nivel-5-16001',16001],
    ['2147483647',2147483647],['2147483648',null],['sopa',null],['sopa-0',null],['sopa9418',null],['',null],
    [undefined,null],['99999999999',null],['9418-sopa',null],['9418/..',null]]) assert.equal(itemIdOf(address),id,address)
  assert.equal(categoryAddress('todos',null),'/')
  assert.equal(categoryAddress('materiais','minerios'),'/categoria/materiais?tipo=minerios')
  assert.equal(searchAddress('a&b #1'),'/busca?q=a%26b%20%231')
})

test('Link direto da ficha: nome vem da API, e o do endereço não aparece',async t=>{
  const [info,release]=later()
  world(t,{[`/items/${BRONZE}`]:info})
  await mount(t,`/item/nome-antigo-${BRONZE}`)
  assert.ok(opened.some(c=>c.pathname===`/items/${BRONZE}/recipes`))
  assert.doesNotMatch(shown(),/nome.antigo|sem nome/i)
  await act(async()=>{release([200,facts(BRONZE)])})
  assert.equal(title(),'Barra de Bronze')
  assert.match(shown(),/Bronze Ingot.*Material.*12 LT.*Fragmento do Cobre/)
  noIdsHere()
})

for(const [how,back] of [['do aparelho',()=>hardwareBack()],['da tela',()=>tap(/^Voltar/)]]){
test('Link direto da ficha: Voltar '+how+' vai ao início',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t,'/item/x-'+BRONZE)
  await tap(/^Fragmento do Cobre/)
  await back()
  assert.equal(title(),'Barra de Bronze')
  await back()
  assert.match(shown(),/Todos Materiais.*Minério de Cobre/)
  // O início por baixo do link direto não herda os parâmetros da ficha no endereço.
  assert.equal(currentAddress(),'/')
  assert.equal(await hardwareBack(),false)
})
}

test('Link direto da ficha com a API fora: aviso e repetição',async t=>{
  const path='/items/'+BRONZE
  const routes=world(t,{[path]:down()})
  await mount(t,'/item/x-'+BRONZE)
  assert.match(shown(),/Item sem nome.*Detalhes do item indisponíveis/)
  routes[path]=[200,facts(BRONZE)]
  await tap(/Tentar de novo/)
  assert.equal(title(),'Barra de Bronze')
})

test('Endereço que não existe mostra não encontrado, com caminho ao início',async t=>{
  world(t,{'/items/999':fail('ITEM_NOT_FOUND',404),'/browse':home([row(ORE)]),
    '/browse?category=nada&offset=0':fail('INVALID_CATEGORY',422)})
  for(const address of ['/item/sopa','/item/sopa-0','/item/9999999999','/item/x-999','/categoria/nada','/nada','/item','/item/a/b']){
    await mount({after(){}},address)
    assert.match(shown(),lost,address)
    assert.ok(!isOpen(),address)
    if(!address.endsWith('999')) assert.ok(!opened.some(c=>c.pathname.startsWith('/items')),address)
    await tap(/^Ir para o início$/)
    assert.match(shown(),/Todos Materiais.*Minério de Cobre/,address)
    assert.equal(await hardwareBack(),false,address)
    await act(()=>ui.unmount())
  }
})

test('Ficha aberta de uma lista que a API não acha mantém o que se sabe dela',async t=>{
  await openBronze(t,{[`/items/${BRONZE}`]:fail('ITEM_NOT_FOUND',404)})
  assert.equal(title(),'Barra de Bronze')
  assert.doesNotMatch(shown(),lost)
})

test('Link direto da categoria com filtro',async t=>{
  world(t,{'/browse?category=materiais&sub=minerios&offset=0':home([row(ORE)])})
  await mount(t,'/categoria/materiais?tipo=minerios')
  assert.deepEqual(selected(),['Materiais','Minérios'])
  assert.match(shown(),/Minério de Cobre/)
})

test('Link direto da busca preenche o campo; sem nome, vai ao início',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t,searchAddress('Bronze & cia'))
  assert.equal(opened.find(c=>c.pathname==='/search').searchParams.get('q'),'Bronze & cia')
  assert.equal(fieldText(),'Bronze & cia')
  assert.match(shown(),/1 item.*Barra de Bronze/)
  await tap(/^Limpar$/)
  assert.match(shown(),/Todos Materiais.*Minério de Cobre/)
  await act(()=>ui.unmount())
  for(const address of ['/busca','/busca?q=','/busca?q=%20']){
    await mount({after(){}},address)
    assert.match(shown(),/Todos Materiais.*Minério de Cobre/,address)
    assert.ok(!opened.some(c=>c.pathname==='/search'))
    await act(()=>ui.unmount())
  }
  await mount({after(){}})
})

test('A suíte do app não sai para a rede',async()=>{
  const before=sockets.length
  await assert.rejects(realFetch('http://127.0.0.1:8999/'))
  assert.equal(sockets.length,before+1,'o bloqueio precisa estar ativo')
  sockets.length=before
})
require('node:test').after(()=>assert.deepEqual(sockets,[],'a suíte tentou acessar a rede'))
