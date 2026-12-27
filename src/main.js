'use strict'
const $=s=>document.querySelector(s), D=$('#dialog'), esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),rub=n=>n.toLocaleString('ru-RU')+' ₽',id=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,7),pad=n=>String(n).padStart(2,'0'),stamp=t=>new Date(t).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
let mode='demo',db,tab='list',rev,mem={},temp=false,timeoutId,opened='',query='',filter='all'
const stateNames={free:'Доступно',book:'Бронь',test:'Проверка',out:'В аренде',block:'На осмотре'}
const hues={free:'#bdea82',book:'#ffda96',test:'#ffda96',out:'#a2ccfa',block:'#ffa994'}
const examples=[
['Экшн-камера',900,'Даша','Карта памяти, кабель и крепление. Проверь запись и звук.'],
['Телескоп',1200,'Антон','Штатив и два окуляра. Проверь крепления и фокусировку.'],
['Мини-проектор',800,'Лена','Блок питания, HDMI, пульт. Проверь изображение и звук.'],
['Шуруповёрт',450,'Павел','Кейс, зарядка и набор бит. Проверь патрон и аккумулятор.'],
['Портативная колонка',500,'Женя','Кабель USB-C. Проверь Bluetooth и динамики.'],
['Бинокль',350,'Женя','Ремешок, чехол, крышки. Проверь фокусировку.']]
function initial(){return {rev:0,spot:'Ростов-на-Дону',items:mode==='demo'?examples.map(([name,price,owner,note],k)=>({id:id(),cell:k+1,k,name,price,owner,note,s:'free'})):[],orders:[],log:[]}}
const key=()=> 'polka.1.'+mode
try{localStorage.setItem('polka.test','1');localStorage.removeItem('polka.test');mode=localStorage.getItem('polka.mode')==='pilot'?'pilot':'demo'}catch{temp=true}
function load(){const saved=temp?mem[key()]:localStorage.getItem(key());db=saved?JSON.parse(saved):initial();rev=db.rev;if(!saved&&!store()){temp=true;db=initial();rev=0;store()}}
function store(){
 const raw=temp?mem[key()]:localStorage.getItem(key())
 if(raw&&JSON.parse(raw).rev!==rev){D.close();load();render();notify('Данные изменились в другой вкладке. Повтори действие.');return false}
 db.rev=rev+1
 try{if(temp)mem[key()]=JSON.stringify(db);else localStorage.setItem(key(),JSON.stringify(db));rev=db.rev;return true}
 catch{db=JSON.parse(raw||'null')||initial();rev=db.rev;problem('Недостаточно места в браузере. Сохрани копию данных и повтори без фото.');return false}
}
function switchTo(t){if(!['pilot','demo'].includes(t))return;mode=t;if(!temp)localStorage.setItem('polka.mode',t);load();go('list');expire()}
function notify(msg){$('#toast').textContent=msg;clearTimeout(timeoutId);timeoutId=setTimeout(()=>$('#toast').textContent='',4200)}
function problem(msg){if(D.open&&$('.error'))$('.error').textContent=msg;else notify(msg)}
const item=n=>db.items.find(x=>x.cell===n),current=x=>db.orders.find(o=>o.item===x.id&&!o.end),freeCell=()=>Array.from({length:40},(_,i)=>i+1).find(n=>!item(n))
function log(x,text){db.log.unshift({at:Date.now(),cell:x.cell,name:x.name,text})}
function finish(msg){if(!store())return;D.close();render();notify(msg)}
function modal(title,content,submit,what=''){
 opened=what
 D.innerHTML='<div class="modalBody"><div class="row"><h2 id="modalTitle">'+esc(title)+'</h2><button class="close" type="button" aria-label="Закрыть" onclick="D.close()">×</button></div>'+(submit?'<form>'+content+'<div role="alert" class="error"></div></form>':content+'<div role="alert" class="error"></div>')+'</div>'
 if(submit)D.querySelector('form').onsubmit=async e=>{e.preventDefault();const f=e.target,b=f.querySelector('[type=submit]');if(b)b.disabled=true;try{await submit(Object.fromEntries(new FormData(f)))}catch(err){problem(err.message)}finally{if(b)b.disabled=false}}
 if(!D.open)D.showModal();D.scrollTop=0
}
function go(next){tab=next;query='';filter='all';D.close();render()}
function mainButton(t,action,ic='plus'){return '<button class="primary" onclick="'+action+'">'+icon(ic)+t+'</button>'}
function submitBtn(t){return '<button type="submit" class="primary wide">'+t+'</button>'}
const badge=x=>'<span class="badge"><i class="dot" style="--c:'+hues[x.s]+'"></i>'+stateNames[x.s]+'</span>'
function render(){
 $('#nav').innerHTML=Object.entries({list:'Каталог',history:'Журнал',stats:'Результаты'}).map(([v,t])=>'<button class="'+(v===tab?'on':'')+'" onclick="go(\''+v+'\')">'+t+'</button>').join('')
 $('#modes').innerHTML='<div class="mode">'+['demo','pilot'].map(m=>'<button class="'+(m===mode?'on':'')+'" onclick="switchTo(\''+m+'\')">'+(m==='demo'?'Демо':'Мой пилот')+'</button>').join('')+'</div>'
 const heading=tab==='list'?'Вещи рядом':tab==='history'?'Журнал выдачи':'Результаты проката'
 $('#app').innerHTML=(temp?'<div class="hint danger">Хранилище недоступно. После перезагрузки записи исчезнут. Скачай резервную копию.</div>':'')+'<div class="row heading"><div><div class="eyebrow">'+icon('pin')+esc(db.spot)+' · '+(mode==='demo'?'Демонстрация':'Ручная выдача')+'</div><h1>'+heading+'</h1></div><div class="flex">'+(tab==='list'?'<button class="secondary" onclick="share()">'+icon('share')+'Поделиться</button>'+mainButton('Добавить вещь','add()'):mainButton('Скачать журнал','csv()','down'))+'</div></div><section id="view"></section>'
 $('#foot').innerHTML='<span>Локально на этом устройстве · '+(mode==='demo'?'Учебные данные':'Данные пилота')+' · Без онлайн-оплаты</span><div class="flex"><button onclick="settings()">Точка выдачи</button><button onclick="backup()">Данные</button></div>'
 if(tab==='list')catalog();else if(tab==='history')historyView();else stats()
}
function catalog(){
 $('#view').innerHTML='<div class="layout"><div><div class="controls"><div class="search">'+icon('search')+'<input aria-label="Поиск по названию" placeholder="Поиск по названию" value="'+esc(query)+'" oninput="query=this.value;cards()"></div><select aria-label="Фильтр по статусу" onchange="filter=this.value;cards()">'+Object.entries({all:'Все статусы',...stateNames}).map(([s,t])=>'<option value="'+s+'" '+(filter===s?'selected':'')+'>'+t+'</option>').join('')+'</select></div><div class="cards" id="cards"></div></div><aside><div class="panel aside"><div class="row"><h2>Шкаф 01</h2><small>'+db.items.length+' из 40 занято</small></div><div class="locker">'+Array.from({length:40},(_,i)=>{const n=i+1,x=item(n);return '<button class="cell '+(x?'occupied':'')+'" title="'+(x?esc(x.name)+' · '+stateNames[x.s]:'Добавить вещь')+'" style="--c:'+(x?hues[x.s]:'')+'" onclick="'+(x?'details':'add')+'('+n+')">'+pad(n)+'</button>'}).join('')+'</div><div class="key">'+[['free','Доступно'],['out','В аренде'],['book','Бронь / тест'],['block','На осмотре']].map(([s,t])=>'<span><i class="dot" style="--c:'+hues[s]+'"></i>'+t+'</span>').join('')+'</div></div><div class="hint">'+(mode==='demo'?'<b>Попробуй выдать камеру</b><br>Выбери ячейку 01 и оформи бронь. Для своих вещей переключись на «Мой пилот».':'<b>Выдача вручную</b><br>Номера обозначают места хранения. На время проката место закреплено за вещью.')+'</div></aside></div>'
 cards()
}
function cards(){
 const visible=db.items.filter(x=>(filter==='all'||x.s===filter)&&x.name.toLowerCase().includes(query.toLowerCase().trim()))
 $('#cards').innerHTML=visible.map(x=>'<button class="card" onclick="details('+x.cell+')">'+pic(x)+'<span class="tag"><i class="dot" style="--c:'+(x.s==='free'?'#308956':hues[x.s])+'"></i>'+stateNames[x.s]+'</span></div><div class="detail"><h3>'+esc(x.name)+'</h3><small>Ячейка '+pad(x.cell)+' · '+esc(x.owner)+'</small><div class="row"><div><span class="price">'+rub(x.price)+'</span><small> / сутки</small></div><span class="arr">'+icon('arrow')+'</span></div></div></button>').join('')||'<div class="empty"><h2>'+(db.items.length?'Ничего не найдено':'Кто готов сдать первую вещь?')+'</h2><p class="muted">'+(db.items.length?'Измени поиск или статус.':'Согласуй с владельцем цену и комплект. После добавления скачай каталог для соседей.')+'</p>'+(db.items.length?'<button class="secondary" onclick="go(\'list\')">Сбросить фильтры</button>':mainButton('Добавить вещь','add()'))+'</div>'
}
function field(name,t,ph='',v='',max=45){return '<label>'+t+'<input required name="'+name+'" maxlength="'+max+'" pattern=".*\\S.*" placeholder="'+esc(ph)+'" value="'+esc(v)+'"></label>'}
async function smallPic(file){
 if(!file?.size)return ''
 if(!['image/jpeg','image/webp','image/png'].includes(file.type)||file.size>14000000)throw Error('Выбери JPG, PNG или WebP до 14 МБ.')
 const im=await createImageBitmap(file),can=document.createElement('canvas'),s=Math.min(1,510/Math.max(im.width,im.height));can.width=Math.round(im.width*s);can.height=Math.round(im.height*s)
 can.getContext('2d').drawImage(im,0,0,can.width,can.height);im.close();return can.toDataURL('image/jpeg',.72)
}
function add(n=freeCell()){
 if(!n){notify('Свободных мест нет. Сними одну вещь с проката.');return}
 modal('Новая вещь · '+pad(n),field('name','Название','Например, проектор')+field('owner','Владелец · видно только тебе','Имя или псевдоним')+'<label>Сутки, ₽<input type="number" placeholder="500" name="price" min="1" max="1000000" required></label><label>Комплект и состояние<textarea required name="note" maxlength="400" placeholder="Кабель, чехол. На крышке царапина."></textarea></label><label>Иллюстрация<select name="k">'+artNames.map((t,i)=>'<option value="'+i+'" '+(i===6?'selected':'')+'>'+t+'</option>').join('')+'</select></label><label>Своё фото вместо иллюстрации<input type="file" name="photo" accept="image/jpeg,image/png,image/webp"></label><small>Фото, описание и цена попадут в каталог. Комиссия сервиса — 20%.</small>'+submitBtn('Разместить в ячейке '+pad(n)),async v=>{
 if(!v.note.trim())throw Error('Опиши состояние вещи.')
 const form=D.querySelector('form'),photo=await smallPic(v.photo)
 if(!D.open||D.querySelector('form')!==form||item(n))return
 const x={name:v.name.trim(),owner:v.owner.trim(),note:v.note.trim(),pic:photo,cell:n,k:+v.k,price:+v.price,s:'free',id:id()}
 db.items.unshift(x);log(x,'Разместил владелец '+x.owner);query='';filter='all';finish('Вещь добавлена в каталог')
 })
}
const paid=(o)=>o.paid?rub(o.total):'Не отмечена'
function details(n){
 const x=item(n);if(!x)return
 const o=current(x),a='<div class="row">'+badge(x)+'<span class="price">'+rub(x.price)+' / сут.</span></div><p>'+esc(x.note)+'</p><small>Владелец · '+esc(x.owner)+'</small>'
 const title=pad(n)+' · '+x.name
 if(x.s==='free'){
 modal(title,a+field('who','Кто берёт','Имя или псевдоним')+'<label>Когда заберёт · по договорённости<input name="pickup" type="datetime-local"></label><label>На сколько суток<input id="days" type="number" min="1" max="30" name="days" value="1" required></label><div class="hint" id="cost"></div>'+submitBtn('Забронировать')+'<button type="button" class="wide" onclick="withdraw('+n+')">Снять с проката</button>',v=>{
 const order={id:id(),item:x.id,name:x.name,cell:n,owner:x.owner,who:v.who.trim(),pickup:v.pickup||'',days:+v.days,total:x.price*v.days,at:Date.now(),paid:false}
 order.fee=Math.round(order.total*.2);db.orders.unshift(order);x.s='book';log(x,'Бронь · '+order.who+' · '+rub(order.total));if(store()){render();details(n)}
 })
 const update=()=>{const t=x.price*Number($('#days').value),f=Math.round(.2*t);$('#cost').textContent=t>0?'Итого '+rub(t)+' · владельцу '+rub(t-f)+' · сервису '+rub(f):'Укажи срок аренды'}
 $('#days').oninput=update;update();return}
 if(x.s==='block'){
 modal(title,a+'<div class="hint danger">'+esc(x.problem)+'</div><p>Выдача заблокирована. Осмотри вещь вручную. Сообщение о проблеме не устанавливает вину.</p>'+field('report','Итог осмотра','Например, заменили разряженную батарею','',220)+submitBtn('Исправно, вернуть в каталог')+'<button type="button" class="wide" onclick="withdraw('+n+')">Передать владельцу</button>',v=>{x.s='free';delete x.problem;log(x,'Осмотр · '+v.report);finish('Снова доступно')});return}
 const b=a+'<div class="hint">'+esc(o.who)+' · '+o.days+' сут. · '+rub(o.total)+'</div>'
 if(x.s==='book')modal(title,b+(o.pickup?'<p>Встреча · '+stamp(o.pickup)+'</p>':'')+'<p>Запусти таймер в момент передачи вещи. На проверку есть три минуты. Списаний нет.</p><button class="primary wide" onclick="start('+n+')">'+(mode==='demo'?'Открыть ячейку '+pad(n)+' · демо':'Передать на проверку')+'</button><button class="wide" onclick="cancelBook('+n+')">Отменить бронь</button>')
 if(x.s==='test'){
 modal(title,b+'<div class="timer" id="timer"></div><p>Проверь комплектность и основные функции. Время истечёт — выдача остановится до ручного осмотра.</p><button class="primary wide" onclick="acceptItem('+n+')">Всё работает · начать аренду</button><button class="wide danger" onclick="issue('+n+',false)">Есть проблема или отказ</button>',null,'timer'+n);tick()}
 if(x.s==='out')modal(title,b+'<p>Вернуть до <b>'+stamp(o.start+86400000*o.days)+'</b><br>Оплата · '+paid(o)+'</p><p>Сверь комплект и состояние с описанием. Проверь основные функции вместе с арендатором.</p><button class="primary wide" onclick="returnItem('+n+')">Принять возврат</button><button class="danger wide" onclick="issue('+n+',true)">Вернуть с замечанием</button>')
}
function withdraw(n){const x=item(n);modal('Снять с проката','<p>Вещь «'+esc(x.name)+'» вернётся владельцу. История сохранится.</p>'+submitBtn('Освободить ячейку'),()=>{db.items=db.items.filter(a=>a!==x);log(x,'Снято с проката');finish('Ячейка свободна')})}
function cancelBook(n){const x=item(n),o=current(x);o.end=Date.now();o.result='Бронь отменена';x.s='free';log(x,o.result);finish(o.result)}
function start(n){const x=item(n);x.s='test';current(x).deadline=Date.now()+180000;log(x,'Начало трёхминутной проверки');if(store()){render();details(n)}}
function tick(){if(!D.open||!$('#timer'))return;const x=item(+opened.slice(5));if(!x||!current(x))return;const sec=Math.max(0,Math.ceil((current(x).deadline-Date.now())/1000));$('#timer').textContent=pad(Math.floor(sec/60))+':'+pad(sec%60)}
function expire(){
 let changed=false
 for(const x of db.items)if(x.s==='test'&&current(x).deadline<=Date.now()){
 const o=current(x);o.end=Date.now();o.result='Время истекло';x.s='block';x.problem='Уточни, где вещь, и проверь её вручную. Аренда не начата.';log(x,o.result);changed=true
 if(opened==='timer'+x.cell)D.close()
 }
 if(changed&&store()){render();notify('Проверка истекла. Вещь на осмотре.')}return changed
}
function acceptItem(n){expire();const x=item(n);if(x.s!=='test')return;current(x).start=Date.now();x.s='out';log(x,'Проверка пройдена · выдано');finish('Аренда начата. Для возврата выбери эту же вещь.')}
function returnItem(n){const x=item(n),o=current(x);modal('Возврат · '+pad(n),'<p>'+esc(x.name)+' · '+rub(o.total)+'</p><label class="check"><input type="checkbox" required>Комплект проверен, вещь исправна и возвращена в ячейку</label>'+receipt(o)+submitBtn('Завершить аренду'),v=>closeOrder(x,o,v,false))}
function receipt(o){return '<label class="check"><input type="checkbox" name="paid">'+(mode==='demo'?'Имитировать оплату ':'Подтверждаю получение ')+rub(o.total)+(mode==='pilot'?' вручную':'')+'</label>'}
function issue(n,rented){const x=item(n),o=current(x);modal('Замечание · '+pad(n),'<p>Укажи, что произошло. Вещь останется заблокированной до проверки. Автоматических штрафов нет.</p>'+field('why','Описание','Например, камера не включается','',220)+(rented?receipt(o):'')+submitBtn('Отправить на осмотр'),v=>{expire();if(x.s!==(rented?'out':'test'))return;closeOrder(x,o,v,true)},'timer'+n)}
function closeOrder(x,o,v,block){
 o.end=Date.now();o.result=block?(o.start?'Возврат с замечанием':'Отказ при проверке'):'Возвращено';o.paid=!!o.start&&!!v.paid;x.s=block?'block':'free'
 if(block)x.problem=v.why.trim()
 log(x,o.result+(block?' · '+v.why:'')+(o.paid?' · оплата '+rub(o.total):''));finish(block?'Выдача заблокирована':'Возврат зарегистрирован')
}
function historyView(){
 const orders=db.orders.map(o=>'<div class="line row"><span><b>'+esc(o.name)+' · '+esc(o.who)+'</b><br><small>'+stamp(o.at)+' · '+esc(o.end?o.result:stateNames[item(o.cell).s])+' · '+rub(o.total)+(o.pickup&&!o.start&&!o.end?'<br>Встреча · '+stamp(o.pickup):'')+'</small></span>'+(o.end?(o.start&&!o.paid?'<button class="secondary" onclick="mark(\''+o.id+'\')">Отметить оплату</button>':o.paid?'Оплачено':'—'):'<button class="secondary" onclick="details('+o.cell+')">Открыть</button>')+'</div>').join('')
 $('#view').innerHTML='<div class="cols"><div class="panel"><h2>Брони и аренды</h2><p></p>'+(orders||'Пока нет броней.')+'</div><div class="panel"><h2>Действия с вещами</h2><p></p>'+db.log.map(l=>'<div class="line"><small>'+stamp(l.at)+' · № '+pad(l.cell)+'</small><p><b>'+esc(l.name)+'</b> · '+esc(l.text)+'</p></div>').join('')+'</div></div>'
}
function mark(oid){const o=db.orders.find(t=>t.id===oid);modal('Отметить оплату','<p>'+esc(o.who)+' · '+esc(o.name)+' · '+rub(o.total)+'</p><p>Это только запись в журнале. Перевод денег не выполняется.</p>'+submitBtn('Подтвердить оплату'),()=>{o.paid=true;log(o,'Получено '+rub(o.total));finish('Оплата учтена')})}
function stats(){
 const paidOrders=db.orders.filter(o=>o.paid),sum=a=>a.reduce((r,o)=>r+o.total,0),fee=a=>a.reduce((r,o)=>r+o.fee,0),a=paidOrders
 const owners=Array.from(new Set(a.map(t=>t.owner)))
 $('#view').innerHTML='<div class="statgrid">'+[['Комиссия 20%',rub(fee(a))],['Оплачено',rub(sum(a))],['Владельцам',rub(sum(a)-fee(a))],['Оплаченных аренд',a.length]].map(([k,v])=>'<div class="panel"><small>'+k+'</small><strong>'+v+'</strong></div>').join('')+'</div><div class="cols"><div class="panel"><h2>От брони до оплаты</h2><p></p>'+[['Брони с начала теста',db.orders.length],['Начали аренду',db.orders.filter(o=>o.start).length],['Вернули',db.orders.filter(o=>o.start&&o.end).length],['Оплатили',a.length],['На осмотре сейчас',db.items.filter(x=>x.s==='block').length]].map(([k,v])=>'<div class="line row"><span>'+k+'</span><b>'+v+'</b></div>').join('')+'</div><div class="panel"><h2>Доля владельцев</h2><p class="muted">По отмеченным оплатам за всё время</p>'+(owners.map(name=>{const list=a.filter(o=>o.owner===name);return '<div class="line row"><span>'+esc(name)+' · '+list.length+' шт.</span><b>'+rub(sum(list)-fee(list))+'</b></div>'}).join('')||'<div class="hint">После возврата отметь оплату. Брони без оплаты сюда не попадут.</div>')+'</div></div><div class="hint">'+(mode==='demo'?'Демо не учитывается в пилоте. ':'')+'Комиссия округляется до рубля за сделку. Суммы показывают распределение поступлений до расходов и налогов. Реальные выплаты проводятся отдельно.</div>'
}
function settings(){modal('Точка выдачи',field('spot','Название для каталога','Например, Ростов · у главного корпуса',db.spot,85)+'<p class="muted">Укажи общее место встречи. Точное время и место передавай лично.</p>'+submitBtn('Сохранить'),v=>{db.spot=v.spot.trim();finish('Место выдачи сохранено')})}
function download(name,data,type){const u=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');a.download=name;a.href=u;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),12000)}
function csv(){
 const lines=[['Бронь UTC','Вещь','Ячейка','Владелец','Арендатор','Встреча (местное время)','Сутки','Цена всего','Выдача UTC','Закрытие UTC','Статус','Получено','Комиссия','Владельцу']]
 const dt=t=>t?new Date(t).toISOString():''
 for(const o of db.orders)lines.push([dt(o.at),o.name,o.cell,o.owner,o.who,o.pickup||'',o.days,o.total,dt(o.start),dt(o.end),o.result||stateNames[item(o.cell).s],o.paid?o.total:0,o.paid?o.fee:0,o.paid?o.total-o.fee:0])
 const quote=v=>'"'+String(v).replace(/^[\s]*[=+@-]/,x=>"'"+x).replaceAll('"','""')+'"'
 download('Polka-'+mode+'.csv','\uFEFF'+lines.map(l=>l.map(quote).join(';')).join('\r\n'),'text/csv;charset=utf-8')
}
function backup(){
 modal('Данные · '+(mode==='demo'?'демо':'мой пилот'),'<p>Записи хранятся в этом браузере по адресу файла. Сделай копию до перемещения файла, очистки браузера или смены устройства. Она содержит имена участников.</p><button class="secondary wide" onclick="download(\'Polka-'+mode+'.json\',JSON.stringify({mode,db}),\'application/json\')">Скачать копию JSON</button><label>Восстановить свою копию<input name="json" type="file" accept=".json" required></label><label class="check"><input type="checkbox" required>Заменить записи текущего режима данными из файла</label>'+submitBtn('Восстановить')+(mode==='demo'?'<button type="button" class="wide" onclick="resetDemo()">Сбросить демо</button>':''),async v=>{
 const form=D.querySelector('form'),a=JSON.parse(await v.json.text())
 if(!D.open||D.querySelector('form')!==form)return
 if(a.mode!==mode||!valid(a.db))throw Error('Нужна корректная копия из этого же режима.')
 db=a.db;query='';filter='all';finish('Данные восстановлены');expire()
 })
}
function valid(t){
 const ok=z=>typeof z==='string'&&/^[a-z0-9]{6,30}$/.test(z),cell=n=>Number.isInteger(n)&&n>=1&&n<=40,txt=x=>typeof x==='string',amount=n=>Number.isInteger(n)&&n>0&&n<=30000000
 if(!t||!txt(t.spot)||!Array.isArray(t.items)||!Array.isArray(t.orders)||!Array.isArray(t.log)||t.items.length>40)return false
 if(new Set(t.items.map(x=>x.cell)).size!==t.items.length||new Set(t.items.map(x=>x.id)).size!==t.items.length)return false
 if(new Set(t.orders.map(o=>o.id)).size!==t.orders.length)return false
 if(!t.orders.every(o=>ok(o.id)&&ok(o.item)&&txt(o.name)&&txt(o.who)&&txt(o.owner)&&Number.isInteger(o.days)&&o.days>=1&&o.days<=30&&Number.isFinite(o.at)&&(!o.pickup||(txt(o.pickup)&&Number.isFinite(Date.parse(o.pickup))))&&typeof o.paid==='boolean'&&(!o.paid||(o.start&&o.end))&&(!o.end||Number.isFinite(o.end))&&(!o.start||Number.isFinite(o.start))&&cell(o.cell)&&amount(o.total)&&o.fee===Math.round(o.total*.2)&&(!o.result||txt(o.result))&&(o.end||t.items.some(x=>x.id===o.item&&x.cell===o.cell))))return false
 return t.items.every(x=>{const ord=t.orders.filter(o=>o.item===x.id&&!o.end)
 return cell(x.cell)&&ok(x.id)&&Number.isInteger(x.k)&&x.k>=0&&x.k<=6&&txt(x.note)&&txt(x.owner)&&txt(x.name)&&amount(x.price)&&txt(x.s)&&Object.hasOwn(stateNames,x.s)&&(!x.pic||txt(x.pic)&&/^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(x.pic))&&(x.s!=='out'||!!ord[0]?.start)&&ord.length===Number(['book','test','out'].includes(x.s))&&(x.s!=='test'||Number.isFinite(ord[0].deadline))})&&t.log.every(l=>cell(l.cell)&&Number.isFinite(l.at)&&txt(l.name)&&txt(l.text))
}
function resetDemo(){if(mode==='demo'&&confirm('Очистить только учебные записи?')){db=initial();tab='list';query='';filter='all';finish('Демо сброшено')}}
function share(){
 const available=db.items.filter(x=>x.s==='free')
 if(!available.length){notify('Нет доступных вещей. Добавь вещь или дождись возврата.');return}
 const text=(mode==='demo'?'ДЕМО · ':'')+'Полка · '+db.spot+'\n'+available.map(x=>pad(x.cell)+' · '+x.name+' — '+rub(x.price)+'/сутки').join('\n')+'\nЧтобы забронировать, ответь мне номером вещи, датой и сроком. Выдача лично, на проверку 3 минуты.'
 modal('Каталог для соседей','<p>Скопируй список в чат. Когда придёт ответ, оформи бронь здесь вручную.</p><textarea class="copy" id="listText" readonly>'+esc(text)+'</textarea><button class="primary wide" onclick="copyList()">Скопировать список</button><button class="secondary wide" onclick="publicFile()">Скачать каталог с фото</button><small>В файле будут только доступные вещи, цены, фото, описания и место выдачи. Это снимок на текущий момент. После изменений создай новый.</small>')
}
async function copyList(){const el=$('#listText');el.select();try{await navigator.clipboard.writeText(el.value)}catch{if(!document.execCommand('copy')){problem('Список выделен. Нажми Ctrl+C.');return}}D.querySelector('.primary').textContent='Скопировано'}
function publicFile(){
 const list=db.items.filter(x=>x.s==='free')
 const html='<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Полка · Вещи рядом</title><style>'+document.querySelector('style').textContent+'</style><main class="wrap"><div class="heading"><h1>Полка · '+esc(db.spot)+'</h1><p class="hint">'+(mode==='demo'?'Демо. ':'')+'Каталог на '+stamp(Date.now())+'. Чтобы взять вещь, ответь отправителю номером, датой и сроком. Согласуй наличие. При выдаче есть три минуты на проверку.</p></div><div class="cards">'+list.map(x=>'<article class="card">'+pic(x)+'</div><div class="detail"><h3>'+pad(x.cell)+' · '+esc(x.name)+'</h3><div class="price">'+rub(x.price)+' / сутки</div><p style="overflow-wrap:anywhere;margin-top:8px">'+esc(x.note)+'</p></div></article>').join('')+'</div></main></html>'
 download('Polka-catalog.html',html,'text/html;charset=utf-8')
}
window.addEventListener('storage',e=>{if(e.key===key()){D.close();load();render();notify('Записи обновлены в другой вкладке')}})
load();render();expire();setInterval(()=>{expire();tick()},500)
