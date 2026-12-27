// Проверка логики собранного HTML с имитацией DOM и часов. Запуск через node tests/test.cjs
const fs=require('node:fs'), path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict')
const page=fs.readFileSync(path.join(__dirname,'..','Polka.html'),'utf8')
const scripts=Array.from(page.matchAll(/<script>([\s\S]*?)<\/script>/g),m=>m[1])
assert.equal(scripts.length,2)
const saved=new Map(),storage={getItem:k=>saved.get(k)||null,setItem:(k,v)=>saved.set(k,v),removeItem:k=>saved.delete(k)}
let time=Date.now(),ctx,els
function run(s){return vm.runInContext(s,ctx)}
function reload(){
 els={}
 function querySelector(k){
    if(k==='#timer'&&!els['#dialog']?.innerHTML?.includes('id="timer"'))return null
    return els[k]??={value:'1',querySelector,close(){this.open=false},showModal(){this.open=true},
      set innerHTML(t){for(const m of t.matchAll(/on(?:click|input|change)="([^"]+)"/g))new Function('event',m[1]);this.html=t},
      get innerHTML(){return this.html||''}}
 }
 querySelector('style').textContent=page.match(/<style>([\s\S]*?)<\/style>/)[1]
 ctx=vm.createContext({localStorage:storage,window:{addEventListener(){}},document:{querySelector},Date:class extends Date{static now(){return time}},
 setInterval(){},setTimeout(){},clearTimeout(){},FormData:class{constructor(f){return Object.entries(f.values)}}})
 scripts.forEach(run)
}
async function submit(values){
 const f=els.form
 f.values=values
 await f.onsubmit({target:f,preventDefault(){}})
 assert.ok(!els['.error']?.textContent,els['.error']?.textContent)
}
async function book(days=1){
 run('details(1)')
 await submit({who:'Гость123',days,pickup:'2027-01-03T11:00'})
 assert.equal(run('item(1).s'),'book')
 assert.match(els['#dialog'].html,/Встреча/)
}
async function main(){
 reload()
 assert.equal((els['#view'].html.match(/class="cell /g)||[]).length,40)
 assert.equal(run('db.items.length'),6)
 await book(2)
 assert.equal(run('db.orders[0].fee'),360)
 run('start(1)')
 assert.equal(els['#timer'].textContent,'03:00')
 time+=82000
 reload()
 run('details(1)')
 assert.equal(els['#timer'].textContent,'01:38')
 time+=98001
 run('acceptItem(1)')
 assert.equal(run('item(1).s'),'block')
 assert.equal(run('db.orders[0].paid'),false)
 run('details(1)');await submit({report:'Всё цело'})
 await book();run('start(1);issue(1,false)');await submit({why:'Не включается'})
 assert.equal(run('item(1).s'),'block')
 assert.equal(run('db.orders[0].paid'),false)
 run('details(1)');await submit({report:'Заряжено'})
 await book();run('cancelBook(1);switchTo("pilot")')
 assert.equal(run('db.items.length'),0)
 run('add()')
 await submit({name:'<Проектор>',owner:'Владелец321',note:'HDMI',k:'2',price:'500'})
 assert.equal(run('item(1).name'),'<Проектор>')
 await book();run('start(1);acceptItem(1);returnItem(1)')
 await submit({paid:'on'})
 assert.equal(run('item(1).s'),'free')
 reload()
 run("go('history');go('stats')")
 for(const t of ['100 ₽','400 ₽','500 ₽'])assert.ok(els['#view'].html.includes(t))
 run('share();download=(name,data)=>{globalThis.file=data};publicFile()')
 assert.ok(!run('file').match(/Гость123|Владелец321|<script>|<Проектор>/))
 assert.ok(run('file').includes('&lt;Проектор&gt;'))
 run('csv()')
 assert.ok(run('file').includes('"500";"100";"400"'))
 const snapshot=run('JSON.stringify({db,mode})')
 assert.equal(run('valid(db)'),true)
 await book();run('start(1);acceptItem(1);issue(1,true)');await submit({why:'Нет кабеля'})
 assert.equal(run('item(1).s'),'block')
 assert.equal(run('db.orders[0].paid'),false)
 run('mark(db.orders[0].id)');await submit({})
 assert.equal(run('db.orders[0].paid'),true)
 run('backup()')
 await submit({json:{text:async()=>snapshot}})
 assert.equal(run('db.orders.length'),1)
 run('withdraw(1)');await submit({})
 assert.equal(run('db.items.length'),0)
 assert.equal(run('valid(db)'),true)
 run("go('history');switchTo('demo')")
 assert.equal(run('db.items.length'),6)
 assert.equal(run('db.orders.length'),3)
 assert.equal(run('valid(db)'),true)
 console.log('OK · 40 ячеек, бронь, таймер, перезапуск, отмена, отказ, выдача, два варианта возврата, оплата, комиссия, каталог, CSV, резервная копия, два режима')
}
main().catch(e=>{console.error(e);process.exitCode=1})
