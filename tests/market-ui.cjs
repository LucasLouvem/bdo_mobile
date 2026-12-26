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
// [carregou, erro], como o useFonts devolve.
let fonts=[true,null], windowSize={width:390,height:844,scale:2,fontScale:1}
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
  useColorScheme:()=>'dark', useWindowDimensions:()=>windowSize,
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
  'expo-modules-core':{}, 'expo-font':{useFonts:()=>fonts}, 'expo-status-bar':{StatusBar:()=>null},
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
  stats:{PA:'4–6',PD:'4',Precisão:'1',Evasão:'2','Redução de dano':'2',Peso:'5'},classes:['Caçadora','Mago','Bruxa']}
let iconUrl=info.iconUrl, marketStatus=404
const calls=[]
const empty='zzzinexistenteqaquatro'
global.fetch=async url=>{
  const target=new URL(url)
  calls.push(target)
  if(/\/recipes$/.test(target.pathname)) return Response.json([])
  if(target.pathname==='/browse') return Response.json(home()[1])
  if(target.pathname==='/categories') return Response.json(CATEGORIES[1])
  if(target.pathname==='/items/4001') return Response.json({...iron,category:null,description:null,stats:{},classes:[]})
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
// Imagens de itens; as outras são os ícones do app.
const pictures=()=>all('Image').filter(image=>image.props.source?.uri)
const field=()=>all('TextInput')[0]
async function search(query){
  // A ficha não tem busca: volta até uma tela que tenha.
  for(let i=0;i<20&&!field();i++) await tap(/^Voltar$/)
  await act(()=>field().props.onChangeText(query))
  await tap(/Buscar/i)
  noIds()
}
async function clear(){
  const button=all('Pressable').find(b=>b.props.accessibilityLabel==='Limpar busca')
  assert.ok(button,'Limpar ausente')
  await act(async()=>{await button.props.onPress()})
}
async function run(){
  await act(async()=>{ui=create(React.createElement(Screen),{createNodeMock:({type})=>({type,measure(){},focus(){focused.push('campo')}})})})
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
    assert.deepEqual(calls.map(c=>c.pathname).sort(),['/items/4001','/items/4001/recipes','/items/4001/sources','/items/4001/uses','/market/4001','/search'])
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
  await act(async()=>{ui=create(React.createElement(Screen,{address}),{createNodeMock:({type})=>({type,measure(){},focus(){focused.push('campo')}})})})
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
test('Imagem servida pela API, com a versão no endereço',async t=>{
  iconUrl='/items/694127/icon?v=0a1b2c3d'
  marketStatus=404
  const address='https://mock.invalid'+iconUrl
  await mount(t)
  await search(dagger.name)
  assert.ok(pictures().some(image=>image.props.source.uri===address))
  await tap(/Adaga Tuvala/)
  assert.ok(pictures().some(image=>image.props.source.uri===address))
})
test('Exemplo de nome no campo',async t=>{
  await mount(t)
  assert.equal(field().props.placeholder,'Nome do item')
})
for(const [icon,status] of [[info.iconUrl,404],[null,404],[info.iconUrl,502]]){
test('Adaga Tuvala com mercado '+status+' e '+(icon?'imagem':'ícone ausente'),async t=>{
  iconUrl=icon
  marketStatus=status
  await mount(t)
  await search(dagger.name)
  assert.deepEqual(calls.map(c=>c.pathname),['/search'])
  const thumbnail=pictures().some(image=>image.props.source?.uri===icon)
  await tap(/Adaga Tuvala/)
  noIds()
  const shown=text(ui.root)
  assert.match(shown,/Adaga Tuvala/)
  assert.doesNotMatch(shown,/Preço base|pratas|Em estoque/i)
  assert.deepEqual(calls.slice(1).map(c=>c.pathname).sort(),['/items/694127','/items/694127/recipes','/items/694127/sources','/items/694127/uses','/market/694127'])
  assert.ok(shown.includes(info.description),shown)
  for(const name of info.classes) assert.ok(shown.includes(name),shown)
  assert.match(shown,/\bPA\b\s*:?\s*4\s*[-–]\s*6/)
  assert.match(shown,/\bPD\b\s*:?\s*4\b/)
  const images=pictures()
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
    assert.deepEqual(calls.slice(1).map(c=>c.pathname).sort(),['/items/694127','/items/694127/recipes','/items/694127/sources','/items/694127/uses','/market/694127'])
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
const facts=id=>({...row(id),category:'Material',description:null,stats:{Peso:names[id][1].length+' LT'},classes:[],versions:1})
// Cada rota devolve [status, corpo] ou uma promessa disso.
function world(t,overrides={}){
  const routes={'/search':[200,[row(BRONZE)]],'/browse':home(),'/categories':CATEGORIES,'/game':[200,{patch:'2026-12-24'}]}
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
const title=()=>all('Text').filter(n=>n.props.accessibilityRole==='header'&&!['Guia BDO','Mercado Central'].includes(n.children.join('')))[0].children.join('')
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

test('Busca em inglês e ingredientes de mesmo nome abrem cada um pelo próprio identificador',async t=>{
  // O outro registro de mesmo nome tem ficha e receita próprias.
  const TWIN=54098, twin={...uses(COPPER,2),id:TWIN}
  world(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,uses(COPPER,5),twin)]],
    [`/items/${TWIN}`]:[200,{...facts(COPPER),id:TWIN,description:'O outro.'}],[`/items/${TWIN}/recipes`]:[200,[]],
    [`/market/${TWIN}`]:NOT_TRADED})
  await mount(t)
  await search('Bronze Ingot')
  assert.equal(calls.filter(c=>c.pathname==='/search').at(-1).searchParams.get('q'),'Bronze Ingot')
  await tap(/Barra de Bronze/)
  const parts=id=>['/items/'+id,`/items/${id}/recipes`,`/items/${id}/sources`,`/items/${id}/uses`,'/market/'+id]
  for(const [index,id] of [[1,TWIN],[0,COPPER]]){
    calls.length=0
    const buttons=all('Pressable').filter(b=>/Fragmento do Cobre/.test(text(b)))
    assert.equal(buttons.length,2)
    await act(async()=>{await buttons[index].props.onPress()})
    assert.deepEqual(calls.map(c=>c.pathname).sort(),parts(id).sort())
    assert.equal(/O outro\./.test(shown()),id===TWIN)
    assert.doesNotMatch(shown(),/54098/)
    noIdsHere()
    await tap(/^Voltar/)
    assert.equal(title(),'Barra de Bronze')
  }
})

test('Ingrediente sem nome aparece e abre a ficha',async t=>{
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{id:54099,name:null,nameEn:null,iconUrl:null,quantity:3})]]})
  assert.match(shown(),/Item sem nome 3×/)
  assert.ok(all('Pressable').some(b=>/Item sem nome/.test(text(b))))
  noIdsHere()
})

// DEV-019: dados do jogo.
test('Quantidade desconhecida nunca vira número, e o aprimoramento fica junto do ingrediente',async t=>{
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[
    recipe(BRONZE,uses(COPPER,null),uses(ORE,null)),
    {...recipe(BRONZE,{...uses(COPPER,1),level:3},uses(ORE,2)),ids:['b'],type:'COOK'}]]})
  await tap(/^Método 1/)
  await tap(/^Método 2/)
  assert.match(shown(),/Aquecimento Quantidade não informada Fragmento do Cobre Copper Shard Minério de Cobre Copper Ore Método 2/)
  assert.match(shown(),/Culinária Fragmento do Cobre Copper Shard Aprimoramento \+3 1× Minério de Cobre Copper Ore 2×/)
  assert.doesNotMatch(shown(),/null|NaN/)
})

test('Texto longo mostra o começo e Ver mais; curto aparece inteiro',async t=>{
  const long='Sopa do jogo.\n\n'+'palavra '.repeat(60)+'fim do texto'
  const routes=await openBronze(t,{[`/items/${BRONZE}`]:[200,{...facts(BRONZE),description:long,effects:['EXP de Saúde +75'],source:'Dados do jogo na SA'}]})
  assert.match(shown(),/Sopa do jogo\.[^]*palavra… Ver mais Outros efeitos EXP de Saúde \+75 .*Peso 12 LT/)
  assert.match(shown(),/Fonte: Dados do jogo na SA/)
  assert.doesNotMatch(shown(),/fim do texto/)
  await tap(/^Ver mais$/)
  assert.match(shown(),/fim do texto/)
  assert.doesNotMatch(shown(),/Ver mais|…/)
  await act(async()=>ui.unmount())
  routes[`/items/${BRONZE}`]=[200,{...facts(BRONZE),description:Array(9).fill('a').join('\n')}]
  await mount(t); await search('Bronze'); await tap(/Barra de Bronze/)
  assert.match(shown(),/Ver mais/,'muitas linhas curtas também')
  await act(async()=>ui.unmount())
  routes[`/items/${BRONZE}`]=[200,{...facts(BRONZE),description:'Curto.',effects:[]}]
  await mount(t); await search('Bronze'); await tap(/Barra de Bronze/)
  assert.match(shown(),/Curto\./)
  assert.doesNotMatch(shown(),/Ver mais|Outros efeitos|Fonte/)
  await act(async()=>ui.unmount())
  routes[`/items/${BRONZE}`]=[200,{...facts(BRONZE),description:'a\nb\nc\nd\ne\nFim da frase.\n'+'g\n'.repeat(9)}]
  await mount(t); await search('Bronze'); await tap(/Barra de Bronze/)
  assert.match(shown(),/Fim da frase… Ver mais/)
})

test('Sem os dados do jogo, a ficha fica com o que o mercado tem e o aviso não culpa a conexão',async t=>{
  const missing=fail('GAME_DATA_UNAVAILABLE',503,'Os dados do jogo não estão disponíveis no momento.','Consulte os preços ou volte mais tarde.')
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:missing,[`/items/${BRONZE}/sources`]:missing,[`/market/${BRONZE}`]:[200,{...detail,id:BRONZE}]})
  assert.ok(!all('Modal').length)
  assert.match(shown(),/Os dados do jogo não estão disponíveis.*129\.000/)
  assert.doesNotMatch(shown(),/internet|conex/i)
})

test('Imagem do jogo vem da API, e endereço estranho é recusado',async t=>{
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{...uses(COPPER,5),iconUrl:'/items/7/icon'})]],
    [`/items/${BRONZE}`]:[200,{...facts(BRONZE),iconUrl:'https://mock.invalid/mercado.png'}]})
  assert.deepEqual(pictures().map(n=>n.props.source.uri),['https://mock.invalid/mercado.png','https://mock.invalid/items/7/icon'])
  for(const iconUrl of ['http://inseguro/x.png','//outro.invalid/x.png','javascript:1','']){
    await act(async()=>ui.unmount())
    await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,{...uses(COPPER,5),iconUrl})]]})
    assert.match(shown(),/Receita indisponível/,iconUrl)
  }
})

test('Aviso de projeto de fãs fica no fim da lista do início e no fim da ficha, uma vez em cada',async t=>{
  world(t,{'/browse':home([row(BRONZE)])})
  await mount(t)
  const notice=/Projeto de fãs, sem vínculo com a Pearl Abyss\. Black Desert e seu conteúdo pertencem à Pearl Abyss\./g
  const last=()=>{assert.equal(shown().match(notice)?.length,1); assert.match(shown(),/à Pearl Abyss\.$/)}
  last()
  await tap(/Barra de Bronze/)
  last()
  await tap(/^Voltar$/)
  await tap(/Materiais/)
  assert.doesNotMatch(shown(),notice)
})

// DEV-023: cada receita é um método, que abre e fecha.
const RECIPES=`/items/${BRONZE}/recipes`
const PLACE='Fragmento do Cobre'
const heads=()=>all('Pressable').filter(b=>/^Método \d/.test(text(b)))
const closedTexts=()=>heads().map(b=>text(b))
const expanded=()=>heads().map(b=>b.props['aria-expanded'])
const other=(n,name)=>({id:59200+n,name,nameEn:null,iconUrl:null})
const method=(n,ingredients,extra={})=>({ids:['m'+n],type:'COOK',station:null,ingredients,...extra})
const [SALT,OIL,FAT]=[other(1,'Sal'),other(2,'Óleo Azul'),other(3,'Banha')]
const need=(item,quantity,level=null)=>({...item,quantity,level})

test('Métodos começam fechados, abrem e fecham em separado, e dizem o que os distingue',async t=>{
  await openBronze(t,{[RECIPES]:[200,[method(1,[need(SALT,1),need(OIL,6)]),method(2,[need(SALT,1),need(FAT,6)])]]})
  assert.deepEqual(closedTexts(),['Método 1 Culinária com Óleo Azul','Método 2 Culinária com Banha'])
  assert.deepEqual(expanded(),[false,false])
  assert.doesNotMatch(shown(),/Sal|\bou\b/)
  await tap(/^Método 2/)
  assert.deepEqual(expanded(),[false,true])
  assert.match(shown(),/Método 2 Culinária com Banha Sal 1× Banha 6×/)
  await tap(/^Método 1/)
  assert.deepEqual(expanded(),[true,true])
  await tap(/^Método 2/)
  assert.deepEqual(expanded(),[true,false])
  assert.match(shown(),/Método 1 Culinária com Óleo Azul Sal 1× Óleo Azul 6× Método 2/)
  noIdsHere()
})

test('Método aberto: seta própria, para baixo e para cima',async t=>{
  await openBronze(t,{[RECIPES]:[200,[method(1,[need(OIL,1)]),method(2,[need(FAT,1)])]]})
  const icons=()=>heads().map(b=>b.findAll(n=>n.type==='Image').map(n=>n.props.testID))
  assert.deepEqual(icons(),[['icone-expandir'],['icone-expandir']])
  await tap(/^Método 1/)
  assert.deepEqual(icons(),[['icone-recolher'],['icone-expandir']])
  const turns=name=>ui.root.findAll(n=>n.type==='Image'&&n.props.testID===name)[0].props.style
  assert.notDeepEqual(turns('icone-expandir'),turns('icone-seta'))
  assert.notDeepEqual(turns('icone-expandir'),turns('icone-recolher'))
})

test('Uma só receita aparece aberta, sem Método 1 nem botão',async t=>{
  await openBronze(t)
  assert.match(shown(),/Receita Aquecimento Fragmento do Cobre Copper Shard 5×/)
  assert.doesNotMatch(shown(),/Método/)
})

test('O que distingue só aparece quando o modo se repete',async t=>{
  const cases=[
    [[method(1,[need(OIL,1)]),method(2,[need(FAT,1)],{type:'HEAT'})],
      ['Método 1 Culinária','Método 2 Aquecimento']],
    [[method(1,[need(OIL,1)],{type:'HOUSE',station:'Forja'}),method(2,[need(FAT,1)],{type:'HOUSE',station:'Moinho'}),
      method(3,[need(FAT,1)],{type:'HOUSE',station:'Forja'})],
      ['Método 1 Forja com Óleo Azul','Método 2 Moinho','Método 3 Forja com Banha']],
    // Só a quantidade, só o aprimoramento, e a quantidade que o jogo não informa.
    [[method(1,[need(OIL,5),need(SALT,1)]),method(2,[need(OIL,1200),need(SALT,1)]),method(3,[need(OIL,null),need(SALT,1)])],
      ['Método 1 Culinária com 5× Óleo Azul','Método 2 Culinária com 1.200× Óleo Azul','Método 3 Culinária com Óleo Azul em quantidade não informada']],
    [[method(1,[need(OIL,1,2)]),method(2,[need(OIL,1,3)])],
      ['Método 1 Culinária com Óleo Azul +2','Método 2 Culinária com Óleo Azul +3']],
    // Um ingrediente a mais, e dois métodos com o mesmo ingrediente próprio em quantidade diferente.
    [[method(1,[need(SALT,1)]),method(2,[need(SALT,1),need(OIL,1)])],
      ['Método 1 Culinária só com os ingredientes em comum','Método 2 Culinária com Óleo Azul']],
    [[method(1,[need(SALT,1),need(OIL,1)]),method(2,[need(SALT,1),need(OIL,2)]),method(3,[need(SALT,1),need(FAT,1)])],
      ['Método 1 Culinária com 1× Óleo Azul','Método 2 Culinária com 2× Óleo Azul','Método 3 Culinária com Banha']],
    // O mesmo ingrediente próprio, e a diferença em um que todos têm.
    [[method(1,[need(SALT,1),need(OIL,1)]),method(2,[need(SALT,9),need(OIL,1)]),method(3,[need(SALT,1),need(FAT,1)])],
      ['Método 1 Culinária com 1× Sal, Óleo Azul','Método 2 Culinária com 9× Sal, Óleo Azul','Método 3 Culinária com Banha']],
  ]
  for(const [recipes,titles] of cases){
    await openBronze(t,{[RECIPES]:[200,recipes]})
    assert.deepEqual(closedTexts(),titles)
    await act(async()=>ui.unmount())
  }
})

test('O que distingue fica em uma linha',async t=>{
  await openBronze(t,{[RECIPES]:[200,[method(1,[need(OIL,1)]),method(2,[need(FAT,1)])]]})
  const line=all('Text').find(n=>n.children.join('')==='com Banha')
  assert.equal(line.props.numberOfLines,1)
})

test('Mostra 5 métodos; os outros entram sem mudar o número nem fechar o que está aberto',async t=>{
  const many=Array.from({length:74},(_,n)=>method(n,[need(OIL,n+1)]))
  await openBronze(t,{[RECIPES]:[200,many]})
  assert.equal(heads().length,5)
  await tap(/^Método 2 /)
  await tap(/^Mostrar todos os 74 métodos$/)
  assert.equal(heads().length,74)
  assert.deepEqual(expanded().flatMap((open,n)=>open?[n]:[]),[1])
  assert.match(closedTexts()[73],/^Método 74 Culinária com 74× Óleo Azul$/)
  assert.doesNotMatch(shown(),/Mostrar todos os/)
})

test('Voltar de um ingrediente encontra o método aberto',async t=>{
  await openBronze(t,{[RECIPES]:[200,[method(1,[need(OIL,1)]),method(2,[uses(COPPER,3)])]]})
  await tap(/^Método 2/)
  await tap(/^Fragmento do Cobre/)
  assert.equal(title(),PLACE)
  await tap(/^Voltar$/)
  assert.deepEqual(expanded(),[false,true])
  assert.match(shown(),/Fragmento do Cobre Copper Shard 3×/)
})

test('Versões mostram só diferenças reais',async t=>{
  const other=over=>({...facts(BRONZE),tradable:false,source:'Jogo',...over})
  const page=[200,{total:12,versions:[other({id:1}),other({id:2,stats:{Peso:'99 LT'}}),other({id:3,source:'Arsha'}),
    // Registro que existe no jogo, mas vazio.
    other({id:5,stats:{},category:null})]}]
  const path=`/items/${BRONZE}/versions?offset=`
  await openBronze(t,{[`/items/${BRONZE}`]:[200,{...facts(BRONZE),source:'Jogo',versions:13}],[path+0]:page,
    [path+4]:[200,{total:12,versions:[other({id:4,category:'Consumível'})]}]})
  assert.ok(!calls.some(c=>/versions/.test(c.pathname)),'versões só sob demanda')
  await tap(/Outras versões \(12\)/)
  assert.match(shown(),/Mesmos dados desta ficha.*99 LT.*Sem atributos para comparar.*Sem atributos para comparar/)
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
  await act(async()=>pictures()[0].props.onError())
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

test('Receita de oficina mostra o nome da oficina; sem ele, só Oficina',async t=>{
  const workshop=(n,station)=>({...recipe(BRONZE,uses(COPPER,n)),ids:['w'+n],type:'HOUSE',station})
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,[workshop(1,'Oficina de Minérios'),workshop(2,null)]]})
  assert.deepEqual(closedTexts(),['Método 1 Oficina de Minérios','Método 2 Oficina'])
})

test('Cada tipo de fabricação tem nome em português',async t=>{
  const labels={HOUSE:'Oficina',HEAT:'Aquecimento',SIMPLE_ALCHEMY:'Alquimia Simples',COOK:'Culinária',
    ALCHEMY:'Alquimia',CRAFT:'Fabricação',DRY:'Desidratação',GRIND:'Moagem',SIMPLE_COOK:'Culinária Simples',
    FIREWOOD:'Corte de Madeira',SHAKE:'Agitação',GUILD:'Fabricação da Guilda',THINNING:'Filtragem',
    ROYALGIFT_COOK:'Culinária Imperial',ROYALGIFT_ALCHEMY:'Alquimia Imperial',NEW_TYPE:'Produção'}
  const recipes=Object.keys(labels).map(type=>({...recipe(BRONZE,uses(COPPER,1)),ids:[type],type}))
  await openBronze(t,{[`/items/${BRONZE}/recipes`]:[200,recipes]})
  await tap(/Mostrar todos os/)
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
  // Visível com o método fechado; aberto, leva ao principal.
  assert.deepEqual(closedTexts(),['Método 1 Aquecimento Subproduto de Barra de Bronze','Método 2 Moagem'])
  assert.doesNotMatch(shown(),/Subprodutos/)
  noIdsHere()
  await tap(/^Método 1/)
  assert.match(shown(),/Método 1 Aquecimento Subproduto de Barra de Bronze Abrir Barra de Bronze Minério de Cobre.*Método 2 Moagem/)
  await tap(/^Abrir Barra de Bronze$/)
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

// Tela inicial com categorias.
const tabs=()=>all('Pressable').filter(b=>b.props.role==='tab')
const selected=()=>tabs().filter(b=>b.props['aria-selected']).map(b=>text(b))
const endReached=()=>act(async()=>{const [list]=all('FlatList'); await list.props.onEndReached()})
const stone=n=>({id:59000+n,name:'Pedra '+n,nameEn:'Stone '+n,iconUrl:null})
const stones=(from,count)=>Array.from({length:count},(_,n)=>stone(from+n))
const type=value=>act(async()=>field().props.onChangeText(value))
const queries=()=>calls.map(c=>c.pathname+c.search)

test('Abre preenchida com os mais vendidos de Todos',async t=>{
  world(t,{'/browse':home([row(BRONZE),row(COPPER)])})
  await mount(t)
  assert.deepEqual(opened.map(c=>c.pathname).sort(),['/browse','/categories','/game'])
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
  await clear()
  assert.equal(field().props.value,'')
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

test('Data dos dados do jogo aparece no início e nas categorias, com uma só consulta',async t=>{
  world(t,{'/browse':home([row(BRONZE)])})
  await mount(t)
  assert.equal(shown().match(/Dados do jogo de 24\/12\/2026/g)?.length,1)
  await tap(/^Materiais$/)
  assert.match(shown(),/Dados do jogo de 24\/12\/2026/)
  assert.equal([...opened,...calls].filter(c=>c.pathname==='/game').length,1)
})

test('Sem a data dos dados, o início funciona sem aviso nem modal',async t=>{
  for(const answer of [down(),[200,{patch:null}],[200,{patch:'ontem'}],[200,[]]]){
    world(t,{'/browse':home([row(BRONZE)]),'/game':answer})
    await mount(t)
    assert.ok(!isOpen())
    assert.match(shown(),/Barra de Bronze/)
    assert.doesNotMatch(shown(),/Dados do jogo|Tentar de novo/)
    await act(async()=>ui.unmount())
  }
})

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
  await clear()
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
  await clear()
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

// DEV-022: o que dá para fazer com o item.
const USES=`/items/${BRONZE}/uses`
const made=(n,extra={})=>({id:59100+n,name:'Produto '+n,nameEn:'Product '+n,iconUrl:null,methods:[{type:'HEAT',station:null}],quantity:3,level:null,...extra})
const manyMade=(from,count)=>Array.from({length:count},(_,n)=>made(from+n))
const usesPage=(items,total=items.length,nextOffset=null)=>[200,{total,items,nextOffset}]
const section=()=>shown().match(/O que dá para fazer(.*?)Mercado/)?.[1]

test('O que dá para fazer fica logo abaixo da Receita, com a forma e a quantidade deste item',async t=>{
  await openBronze(t,{[USES]:usesPage([made(1),
    made(2,{quantity:null,methods:[{type:'HOUSE',station:'Oficina de Minérios'},{type:'COOK',station:null}]}),
    made(3,{quantity:1200,level:15,methods:[{type:'NOVO',station:null}]})])})
  assert.match(shown(),/Receita Aquecimento Fragmento do Cobre.*O que dá para fazer Produto 1 .*Mercado/)
  assert.equal(section().replace(/\s+/g,' ').trim(),
    'Produto 1 Aquecimento usa 3 Produto 2 Oficina de Minérios, Culinária Produto 3 Produção Exige este item no +15 usa 1.200')
  const spoken=all('Text').map(n=>n.props.accessibilityLabel).filter(Boolean)
  assert.deepEqual(spoken,['usa 3 deste item','usa 1.200 deste item'])
  assert.doesNotMatch(section(),/3×|Ver todos/)
  noIdsHere()
})

test('Tocar no produto abre a ficha dele, e Voltar retorna',async t=>{
  await openBronze(t,{[USES]:usesPage([{...made(1),...row(COPPER)}]),[`/items/${BRONZE}/recipes`]:[200,[]]})
  await tap(/Fragmento do Cobre/)
  assert.equal(title(),'Fragmento do Cobre')
  assert.match(shown(),/Receita Aquecimento Minério de Cobre/)
  await tap(/^Voltar$/)
  assert.equal(title(),'Barra de Bronze')
  assert.match(section(),/Fragmento do Cobre/)
})

test('Começa com 5, Ver todos mostra a página sem consultar, e o resto vem de 30 em 30',async t=>{
  const routes=await openBronze(t,{[USES+'?offset=0']:usesPage(manyMade(0,30),62,30),[USES+'?offset=30']:down()})
  const count=()=>section().match(/Produto \d+/g).length
  assert.equal(count(),5)
  calls.length=0
  await tap(/^Ver todos \(62\)$/)
  assert.equal(count(),30)
  assert.equal(calls.length,0)
  await tap(/^Mostrar mais \(32 restantes\)$/)
  assert.ok(!isOpen())
  assert.equal(count(),30)
  assert.match(section(),/Mensagem da API.*Tentar de novo/)
  // Uma página nova dos dados pode repetir o que já veio.
  routes[USES+'?offset=30']=usesPage(manyMade(29,30),62,60)
  await tap(/^Tentar de novo$/)
  assert.equal(count(),59)
  routes[USES+'?offset=60']=usesPage(manyMade(60,2),62)
  await tap(/^Mostrar mais \(2 restantes\)$/)
  assert.equal(count(),61)
  assert.doesNotMatch(section(),/Mostrar mais|Ver todos/)
})

test('Item sem uso, item usado só na própria receita e API sem a rota',async t=>{
  await openBronze(t,{[USES]:usesPage([])})
  assert.equal(section().trim(),'Nenhuma receita usa este item.')
  await act(async()=>ui.unmount())
  await openBronze(t,{[USES]:usesPage([]),[`/items/${BRONZE}/recipes`]:[200,[recipe(BRONZE,uses(BRONZE,1),uses(ORE,1))]]})
  assert.equal(section().trim(),'Só a própria receita, acima, usa este item.')
  await act(async()=>ui.unmount())
  await openBronze(t,{[USES]:fail('ROUTE_NOT_FOUND',404)})
  assert.doesNotMatch(shown(),/O que dá para fazer|Tentar de novo/)
})

test('Falha ou resposta inválida fica só na seção, com Tentar de novo',async t=>{
  for(const broken of [down(),usesPage([{...made(1),methods:null}]),usesPage([{...made(1),quantity:'3'}]),[200,[]]]){
    const routes=await openBronze(t,{[USES]:broken})
    assert.ok(!isOpen())
    assert.match(shown(),/Fragmento do Cobre.*O que dá para fazer.*indisponível.*Tentar de novo.*Mercado/)
    routes[USES]=usesPage([made(1)])
    await tap(/^Tentar de novo$/)
    assert.match(section(),/Produto 1/)
    await act(async()=>ui.unmount())
  }
})

// DEV-013: Como conseguir.
const from=(method,total,places=[])=>({method,total,places})
const SOURCES=`/items/${BRONZE}/sources`
const placesPage=(places,total,nextOffset=null)=>[200,{total,places,nextOffset}]

test('Como conseguir vem antes da Receita, agrupado por forma; o que a tela não conhece fica de fora',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('vendors',1,['Adin · Velia']),from('gathering',2,['Bétula','Lobo']),
    from('nodes',19,['Lugar A']),from('fishing',1,['Lago'])]]})
  assert.match(shown(),/12 LT.*Como conseguir Coleta Bétula Lobo Produção em nodes Lugar A Ver todos \(19\) Compra de NPC Adin · Velia .*Receita/)
  assert.doesNotMatch(shown(),/Lago/)
  noIdsHere()
})

test('Sem dados, ou em uma API sem a rota, a seção não aparece',async t=>{
  for(const answer of [[200,[]],[200,[from('fishing',1,['Lago'])]],fail('ROUTE_NOT_FOUND',404),fail('ITEM_NOT_FOUND',404)]){
    await openBronze(t,{[SOURCES]:answer})
    assert.doesNotMatch(shown(),/Como conseguir|Tentar de novo/)
    assert.ok(!isOpen())
    await act(async()=>ui.unmount())
  }
})

test('Ver todos carrega os lugares em páginas, sem repetir',async t=>{
  const path=`${SOURCES}/gathering?offset=`
  const first=Array.from({length:50},(_,n)=>'Lugar '+n)
  const routes=await openBronze(t,{[SOURCES]:[200,[from('gathering',52,['Lugar 0','Lugar 1','Lugar 2'])]],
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

test('Falha da seção fica no local; se toda a ficha falhar, há um só modal',async t=>{
  const routes=await openBronze(t,{[SOURCES]:down()})
  assert.ok(!isOpen())
  assert.match(shown(),/Como conseguir.*indisponível.*Tentar de novo.*Receita.*Fragmento do Cobre/)
  routes[SOURCES]=[200,[from('vendors',1,['Adin'])]]
  await tap(/Tentar de novo/)
  assert.match(shown(),/Como conseguir Compra de NPC Adin/)
  await act(async()=>ui.unmount())
  const all=await openBronze(t,{[SOURCES]:down(),[`/items/${BRONZE}`]:down(),[`/items/${BRONZE}/recipes`]:down(),[`/market/${BRONZE}`]:down()})
  assert.ok(isOpen())
  all[SOURCES]=[200,[from('vendors',1,['Adin'])]]
  await tap(/^Tentar de novo$/)
  assert.ok(!isOpen())
  assert.match(shown(),/Compra de NPC Adin/)
})

test('Voltar conserva os lugares já abertos',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('nodes',2,['Lago'])]],[`${SOURCES}/nodes?offset=0`]:placesPage(['Lago','Velia'],2)})
  await tap(/Ver todos/)
  await tap(/^Fragmento do Cobre/)
  assert.doesNotMatch(shown(),/Velia/)
  calls.length=0
  await tap(/^Voltar/)
  assert.match(shown(),/Produção em nodes Lago Velia/)
  assert.equal(calls.length,0)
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

// DEV-017: fetch simulado em todos os testes, e nenhum soquete aberto.
// O que a troca de navegação não pode mudar no Android. Escritos antes dela, sobre a tela única.
// O sistema chama do último registrado ao primeiro, até alguém responder. Ninguém: sai do app.
const hardwareBack=async()=>{
  let handled=false
  await act(async()=>{handled=[...backHandlers].reverse().some(h=>h())})
  return handled
}
const fieldText=()=>field().props.value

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
  await clear()
  assert.equal(await hardwareBack(),false)
  await search('Bronze')
  assert.equal(await hardwareBack(),true)
  assert.equal(fieldText(),'','fechar a busca limpa o campo')
  assert.deepEqual(selected(),['Culinária'])
  assert.equal(await hardwareBack(),false)
})

test('Android: busca nova fecha a busca anterior',async t=>{
  await openBronze(t)
  await tap(/^Fragmento do Cobre/)
  assert.equal(await hardwareBack(),true)
  assert.equal(await hardwareBack(),true)
  assert.equal(fieldText(),'Bronze')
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

test('Android: a ficha não tem busca; ao voltar, o texto continua, e limpar vai ao início',async t=>{
  await openBronze(t)
  assert.ok(!field())
  assert.equal(await hardwareBack(),true)
  assert.match(shown(),/1 item.*Barra de Bronze/)
  assert.equal(fieldText(),'Bronze')
  await clear()
  assert.equal(fieldText(),'')
  assert.match(shown(),/Todos Materiais/)
  assert.equal(await hardwareBack(),false)
})

test('Apagar o texto de uma busca volta ao início com o cursor no campo; tocar em limpar, não',async t=>{
  world(t)
  await mount(t)
  await search('Bronze')
  focused.length=0
  await type('')
  assert.match(shown(),/Todos Materiais/)
  assert.deepEqual(focused,['campo'])
  await search('Bronze')
  await clear()
  assert.deepEqual(focused,['campo'])
})

test('Android: abrir um item do início não mexe no texto digitado',async t=>{
  world(t,{'/browse':home([row(ORE)])})
  await mount(t)
  await type('Bro')
  await tap(/^Minério de Cobre/)
  assert.equal(title(),'Minério de Cobre')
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
  await clear()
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

// DEV-020: aparência nova.
const {StyleSheet}=native
const styleOf=node=>StyleSheet.flatten(typeof node.props.style==='function'?node.props.style({pressed:false}):node.props.style)
const icons=(name,node=ui.root)=>node.findAll(n=>n.type==='Image'&&n.props.testID==='icone-'+name&&isShown(n))
const sources=()=>fs.readdirSync(SRC,{recursive:true}).filter(f=>/\.tsx?$/.test(f)).map(f=>[f,fs.readFileSync(SRC+'/'+f,'utf8')])
const marketRow=[200,{...detail,id:BRONZE}]

test('Início: nome do site, título, busca e só depois as categorias e a lista',async t=>{
  world(t,{'/browse':home([row(BRONZE)])})
  await mount(t)
  assert.match(shown(),/^Guia BDO Mercado Central Buscar Todos Materiais Culinária .*Barra de Bronze Bronze Ingot/)
  assert.equal(icons('busca').length,1)
})

test('Ficha: no topo só Voltar, sem título do site nem busca',async t=>{
  await openBronze(t)
  assert.match(shown(),/^Voltar Barra de Bronze Bronze Ingot Material/)
  assert.doesNotMatch(shown(),/Guia BDO|Mercado Central |Buscar/)
  assert.ok(!field())
  assert.equal(icons('voltar').length,1)
})

test('Seta só no que abre uma ficha',async t=>{
  await openBronze(t,{[SOURCES]:[200,[from('gathering',2,['Bétula','Lobo'])]],'/browse':home([row(ORE)])})
  const opens=all('Pressable').filter(b=>icons('seta',b).length)
  assert.deepEqual(opens.map(b=>text(b)),['Fragmento do Cobre Copper Shard 5×'])
  assert.equal(icons('seta').length,1)
  await tap(/^Voltar$/)
  assert.equal(icons('seta').length,1,'uma por item da lista')
})

test('Preço base vem em cartão próprio, antes dos outros valores',async t=>{
  await openBronze(t,{[`/market/${BRONZE}`]:marketRow})
  const card=node=>{let n=node;while(!(n.type==='View'&&styleOf(n)?.borderWidth))n=n.parent;return n}
  const at=label=>card(all('Text').find(n=>n.children.join('')===label))
  assert.match(text(at('Preço base')),/^Preço base 129\.000 pratas$/)
  assert.match(text(at('Em estoque')),/^Em estoque 167\.772 Preço mínimo .*Última venda Sem registro$/)
})

test('Modal: aviso, textos e botões; sem repetir quando o erro não permite',async t=>{
  const routes=world(t,{'/browse':down()})
  await mount(t)
  assert.equal(icons('aviso').length,1)
  assert.deepEqual(all('Pressable').map(b=>text(b)),['Tentar de novo','Fechar'])
  await act(()=>ui.unmount())
  routes['/browse']=fail('INVALID_OFFSET',422)
  await mount({after(){}})
  assert.deepEqual(all('Pressable').map(b=>text(b)),['Entendi'])
  await act(()=>ui.unmount())
  await mount({after(){}})
})

test('Toda letra usa a fonte do app, e todo alvo de toque tem ao menos 48',async t=>{
  const check=place=>{
    for(const node of all('Text')) assert.match(styleOf(node)?.fontFamily??'',/^RedditSans-/,`${place}: ${node.children.join('')}`)
    for(const node of all('TextInput')) assert.match(styleOf(node).fontFamily,/^RedditSans-/)
    for(const node of all('Pressable')){
      const {minHeight,minWidth=48}=styleOf(node)
      assert.ok(minHeight>=48&&minWidth>=48,`${place}: ${text(node)||node.props.accessibilityLabel} tem ${minHeight}`)
    }
  }
  const routes=world(t,{'/browse?category=materiais&offset=0':down(),'/browse':home([row(BRONZE)]),[SOURCES]:[200,[from('nodes',9,['Lago'])]],
    [`/items/${BRONZE}`]:[200,{...facts(BRONZE),description:'a\n'.repeat(20),effects:['X'],classes:['Y'],source:'Jogo',versions:3,hasByproducts:true}],
    [`/items/${BRONZE}/byproducts`]:[200,[row(ORE)]],[`/items/${BRONZE}/versions`]:[200,{total:2,versions:[{...facts(ORE),tradable:false}]}],
    [`/market/${BRONZE}`]:marketRow})
  await mount(t)
  check('início')
  await type('Bro'); check('campo preenchido')
  await tap(/^Barra de Bronze/)
  await tap(/^Outras versões/)
  check('ficha')
  await tap(/^Voltar$/)
  await search('Bronze'); check('busca')
  await clear()
  await tap(/^Materiais$/); check('modal')
  await tap(/^Fechar$/); check('aviso no local')
  await act(()=>ui.unmount())
  await mount({after(){}},'/nada'); check('não encontrado')
  assert.ok(routes)
})

test('Sem a fonte, por erro ou demora, o app abre do mesmo jeito',async t=>{
  t.after(()=>{fonts=[true,null]})
  world(t,{'/browse':home([row(BRONZE)])})
  fonts=[false,new Error('fonte')]
  await mount(t)
  assert.match(shown(),/Barra de Bronze/)
  await act(()=>ui.unmount())
  t.mock.timers.enable({apis:['setTimeout']})
  fonts=[false,null]
  await act(async()=>{ui=create(React.createElement(Screen),{createNodeMock:({type})=>({type,measure(){},focus(){focused.push('campo')}})})})
  assert.doesNotMatch(shown(),/Barra de Bronze/)
  await act(async()=>{t.mock.timers.tick(3000)})
  t.mock.timers.reset()
  await act(async()=>{})
  assert.match(shown(),/Guia BDO/)
})

test('Tela estreita ou letra grande: a imagem da ficha sobe para cima do nome',async t=>{
  t.after(()=>{windowSize={...windowSize,width:390,fontScale:1}})
  const direction=()=>{let n=all('Text').find(n=>n.children.join('')==='Barra de Bronze');while(styleOf(n)?.gap===undefined||!n.findAll(m=>m.props.testID==='icone-padrao').length)n=n.parent;return styleOf(n).flexDirection}
  for(const [width,fontScale,expected] of [[390,1,'row'],[360,1,'row'],[390,1.5,'column'],[360,2,'column']]){
    windowSize={...windowSize,width,fontScale}
    await openBronze(t)
    assert.equal(direction(),expected,`${width} × ${fontScale}`)
    await act(()=>ui.unmount())
  }
  windowSize={...windowSize,width:390,fontScale:1}
  await mount({after(){}})
})

test('Letra grande: o botão Buscar desce, e o campo ocupa a linha toda',async t=>{
  t.after(()=>{windowSize={...windowSize,width:390,fontScale:1}})
  const form=()=>{let n=field();while(!/Buscar/.test(text(n))) n=n.parent;return styleOf(n).flexDirection}
  for(const [width,fontScale,expected] of [[390,1,'row'],[360,1,'row'],[390,1.5,'column'],[360,2,'column']]){
    windowSize={...windowSize,width,fontScale}
    world(t)
    await mount(t)
    assert.equal(form(),expected,`${width} × ${fontScale}`)
    await act(()=>ui.unmount())
  }
  await mount({after(){}})
})

test('Cores: nenhuma antiga, só em theme.ts, e com contraste para ler',()=>{
  const old=/#(?:10141b|1a212c|5d6b7e|f1f4f8|a3afbf|efc566|ff9b8f)\b/i
  const config=fs.readFileSync(SRC+'/../app.json','utf8')
  assert.doesNotMatch(config,old)
  for(const [file,code] of sources()){
    assert.doesNotMatch(code,old,file)
    if(file!=='theme.ts') assert.doesNotMatch(code,/(?<!border)(?:padding|margin|gap|width|height|radius)\w*: -?(?:[2-9]|\d\d)/i,file)
    if(file!=='theme.ts') assert.doesNotMatch(code,/#[0-9a-f]{3,8}\b|rgba?\(|font(?:Size|Family): ['\d]|borderRadius: \d/i,file)
  }
  const {colors,goldStops}=require(SRC+'/theme.ts')
  const expo=JSON.parse(config).expo
  const splash=expo.plugins.find(([name])=>name==='expo-splash-screen')[1]
  assert.deepEqual([expo.backgroundColor,expo.web.backgroundColor,expo.web.themeColor,splash.backgroundColor],Array(4).fill(colors.background))
  assert.match(fs.readFileSync(SRC+'/../public/index.html','utf8'),new RegExp(`background-color: ${colors.background};`))
  const light=hex=>{const [r,g,b]=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(c=>c<=.03928?c/12.92:((c+.055)/1.055)**2.4);return .2126*r+.7152*g+.0722*b}
  const contrast=(a,b)=>{const [x,y]=[light(a),light(b)].sort((m,n)=>n-m);return (x+.05)/(y+.05)}
  for(const back of ['background','surface','field','chip','modal','outline']) for(const front of ['text','muted','gold'])
    assert.ok(contrast(colors[front],colors[back])>=4.5,`${front} em ${back}`)
  for(const stop of goldStops) assert.ok(contrast(colors.onGold,stop)>=4.5,stop)
})

test('A suíte do app não sai para a rede',async()=>{
  const before=sockets.length
  await assert.rejects(realFetch('http://127.0.0.1:8999/'))
  assert.equal(sockets.length,before+1,'o bloqueio precisa estar ativo')
  sockets.length=before
})
require('node:test').after(()=>assert.deepEqual(sockets,[],'a suíte tentou acessar a rede'))
