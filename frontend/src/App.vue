<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import {usePolka,names,money,date} from './store'
import PhotoView from './components/PhotoView.vue'
import ItemArt from './components/ItemArt.vue'
const s=usePolka()
const tab=ref('catalog'),search=ref(''),filter=ref('all'),loginName=ref('renter'),password=ref(''),isRegister=ref(false),fullName=ref('')
const selected=ref<any>(null),dialog=ref(false),newDialog=ref(false),rules=ref(false),days=ref(1)
const issue=ref(''),chargeAnswer=ref('yes'),returnedTag=ref(''),returnedParts=ref(''),placed=ref(false),closed=ref(false),connected=ref(false),chargeLevel=ref(0)
const photoKind=ref('catalog'),tag=ref(''),observedTag=ref(''),cell=ref<number|undefined>(),serial=ref(''),diagnosis=ref(''),independent=ref(false)
const form=ref({name:'',description:'',daily_price:500,category:'other',components:'Основной предмет',charge_required:false})
const claimNote=ref(''),claimAmount=ref(0),liableRole=ref('renter'),score=ref(5),scoreRole=ref('renter'),scoreReason=ref(''),rateRental=ref<number|undefined>()
const refundRental=ref<number|undefined>(),refundAmount=ref(0)
const selectedPhoto=ref<any>(null)
const selectedClaim=ref<any>(null),appealReason=ref('')
const me=computed(()=>s.state?.me),items=computed(()=>s.state?.items||[])
const rentals=computed(()=>s.state?.rentals||[])
const itemBy=(id:number)=>items.value.find((i:any)=>i.id===id)
const latestRental=computed(()=>selected.value?rentals.value.filter((r:any)=>r.item_id===selected.value.id&&(!me.value||r.renter_id===me.value.id||me.value.staff)).slice(-1)[0]:null)
const freshItem=computed(()=>items.value.find((i:any)=>i.id===selected.value?.id)||selected.value)
const isOwner=computed(()=>freshItem.value?.owner===me.value?.id||me.value?.staff)
const isRenter=computed(()=>latestRental.value&&(latestRental.value.renter_id===me.value?.id||me.value?.staff))
const activeRentals=computed(()=>rentals.value.filter((r:any)=>['reserved','waiting','checking','active','return_due'].includes(r.state)))
const shown=computed(()=>items.value.filter((i:any)=>
 (tab.value!=='owner'||i.owner===me.value?.id||me.value?.staff)&&
 (tab.value!=='catalog'||['available','reserved','checking','rented','charging','quarantine','paused'].includes(i.status))&&
 (filter.value==='all'||i.category===filter.value)&&
 (i.name+' '+i.description).toLowerCase().includes(search.value.toLowerCase())))
const categories=[['all','Все вещи'],['camera','Камеры'],['drill','Инструменты'],['projector','Техника'],['vacuum','Для дома']]
const labels:Record<string,string>={camera:'Съёмка',drill:'Мастерская',projector:'Кино и презентации',vacuum:'Чистота',other:'Разное'}
const pic=(id:number)=>(s.state?.photos||[]).find((p:any)=>p.item_id===id&&p.kind==='catalog')
const myPhotoList=computed(()=>(s.state?.photos||[]).filter((p:any)=>p.item_id===selected.value?.id))
const currentCell=computed(()=>(s.state?.cells||[]).find((c:any)=>c.id===freshItem.value?.cell))
const currentLocker=computed(()=>(s.state?.lockers||[]).find((l:any)=>l.id===currentCell.value?.locker_id))
const ratingText=(r:any)=>r?.value===null?'Новый участник':r?.value?.toFixed(2)+' · '+r?.count
const secondsLeft=computed(()=>latestRental.value?.inspection_due?Math.max(0,Math.ceil((new Date(latestRental.value.inspection_due).getTime()-new Date(s.state.now).getTime())/1000)):0)
const timer=computed(()=>String(Math.floor(secondsLeft.value/60)).padStart(2,'0')+':'+String(secondsLeft.value%60).padStart(2,'0'))
const ticket=computed(()=>(s.state?.tickets||[]).find((t:any)=>t.rental_id===latestRental.value?.id))
function open(i:any){selected.value=i;dialog.value=true;rules.value=false;days.value=1;issue.value='';placed.value=false;closed.value=false;connected.value=false;returnedTag.value=i.tag||'';returnedParts.value=i.components.join('\n');photoKind.value=i.status==='draft'?'baseline':'catalog';tag.value=i.tag||'';observedTag.value='';serial.value=i.serial||''}
async function rentalAct(kind:string,data:any={}){if(latestRental.value)await s.act(kind,{rental:latestRental.value.id,...data})}
async function createItem(){
 const result=await s.act('new_item',{...form.value,components:form.value.components.split('\n').map(x=>x.trim()).filter(Boolean)})
 if(result){newDialog.value=false;tab.value='owner';const i=itemBy(result.item);if(i)open(i)}
}
async function uploadPhoto(e:Event){
 const target=e.target as HTMLInputElement,file=target.files?.[0]
 if(file&&selected.value)await s.upload(selected.value.id,photoKind.value,file,['issue','return','damage'].includes(photoKind.value)?latestRental.value?.id:undefined)
 target.value=''
}
const visibleTabs=computed(()=>[['catalog','Каталог'],['orders','Мои заказы'],['owner','Мои вещи'],['claims','Обращения'],['account','Аккаунт'],...(me.value?.staff?[['sim','Симулятор'],['payments','Платежи'],['journal','Журнал']]:[])])
let poll:ReturnType<typeof setInterval>|undefined
onMounted(async()=>{
 try{await s.refresh()}catch(e){s.error=e instanceof Error?e.message:'Проверьте соединение'}
 poll=setInterval(async()=>{if(s.token&&!s.busy){try{await s.refresh()}catch(e){s.error=e instanceof Error?e.message:'Нет связи с backend'}}},3000)
})
onUnmounted(()=>{if(poll)clearInterval(poll)})
async function downloadOriginal(p:any){
 await s.run(async()=>{
  const response=await fetch('/api/photos/'+p.id+'/original/',{headers:{Authorization:'Token '+s.token}})
  if(!response.ok)throw new Error('Снимок недоступен для этого аккаунта.')
  const url=URL.createObjectURL(await response.blob()),a=document.createElement('a')
  a.href=url;a.download=p.original_name||('photo-'+p.id);a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 })
}
function scoreClaim(c:any){selectedClaim.value=c;claimNote.value=c.decision||'';claimAmount.value=Number(c.proposed_amount||0)}
</script>

<template>
<div v-if="!s.state" class="login-layout">
 <section class="login-story"><a class="brand" href="/"><span class="brand-mark">▦</span> полка<span class="brand-dot">.</span></a>
  <div><span class="eyebrow">ВЕЩИ НУЖНЫ НА ВРЕМЯ</span><h1>Больше возможностей.<br>Меньше вещей<br>на полке.</h1><p>Камера на выходные, дрель на час,<br>проектор для вечера с друзьями.</p></div>
  <div class="login-bottom"><span>01 / Локальный прототип</span><span>Платежи и шкаф — симуляция</span></div>
 </section>
 <main class="login-form"><div class="form-card"><span class="eyebrow">ПОЛКА · V1</span><h2>{{isRegister?'Создать аккаунт':'С возвращением'}}</h2><p class="muted">Войдите, чтобы взять вещь или разместить свою.</p>
  <form @submit.prevent="s.login(loginName,password,isRegister,fullName)">
   <label v-if="isRegister">Ваше имя<input v-model="fullName" autocomplete="name" required></label>
   <label>Логин<input v-model="loginName" autocomplete="username" required></label>
   <label>Пароль<input v-model="password" type="password" :autocomplete="isRegister?'new-password':'current-password'" required></label>
   <p v-if="s.error" role="alert" class="error">{{s.error}}</p>
   <Button :label="isRegister?'Зарегистрироваться':'Войти'" type="submit" :loading="s.busy" class="wide"/>
  </form>
  <button class="link-button" @click="isRegister=!isRegister">{{isRegister?'Уже есть аккаунт? Войти':'Создать новый аккаунт'}}</button>
  <div class="demo-guide"><b>Для первого запуска</b><p>Логины <code>renter</code>, <code>owner</code>, <code>admin</code>.<br>Пароль указан вами в <code>.env</code> при запуске.</p></div>
 </div></main>
</div>
<div v-else class="app-shell">
 <aside class="sidebar"><a class="brand" href="/"><span class="brand-mark">▦</span> полка<span class="brand-dot">.</span></a>
  <span class="sidebar-note">ВЕЩИ РЯДОМ</span>
  <nav><button v-for="([id,title],idx) in visibleTabs" :key="id" :class="{selected:tab===id}" @click="tab=id"><span class="nav-icon">{{['◈','▤','▦','◎','◉','⚙','₽','≡'][idx]}}</span>{{title}}<span v-if="id==='orders'&&activeRentals.length" class="count">{{activeRentals.length}}</span></button></nav>
  <div class="sidebar-bottom"><span class="dot"></span> Локальная мастерская<p>V1 · без реальных списаний</p><a href="https://github.com/St1o/renting_items" target="_blank" rel="noreferrer">О проекте ↗</a></div>
 </aside>
 <div class="main-wrap">
  <header class="topbar"><span class="place"><span class="dot"></span> Полка · мастерская</span><div class="user-block"><span class="avatar">{{me.name[0]}}</span><span><b>{{me.name}}</b><small>{{me.staff?'Оператор':me.username}}</small></span><button @click="s.logout()" aria-label="Выйти" class="exit">↪</button></div></header>
  <div v-if="s.error||s.notice" class="feedback" :class="{bad:s.error}" role="status"><span>{{s.error||s.notice}}</span><button @click="s.error='';s.notice=''">×</button></div>
  <main>
   <template v-if="tab==='catalog'||tab==='owner'">
    <div class="page-top"><div><span class="eyebrow">РЯДОМ, КОГДА ПОНАДОБИТСЯ</span><h1>{{tab==='owner'?'Вещи, которые работают на вас':'Что возьмём сегодня?'}}</h1><p class="muted">{{tab==='owner'?'Разместите вещь, подтвердите метку и следите за её историей.':'Выберите вещь, забронируйте и проверьте её у шкафа.'}}</p></div><Button label="+ Разместить вещь" @click="newDialog=true" severity="secondary"/></div>
    <div v-if="tab==='catalog'" class="hero"><div><span class="eyebrow">ПОЛЬЗОВАТЬСЯ ПРОЩЕ, ЧЕМ ХРАНИТЬ</span><h2>Нужная вещь.<br>В нужный момент.</h2><p>Берите в аренду у людей рядом.<br>Всё остальное останется на полке.</p><span class="hero-note">Самовыдача в шкафу · 5 минут на осмотр</span></div><div class="hero-art"><ItemArt category="camera"/><span class="floating-tag">На ваши выходные ↗</span></div></div>
    <div class="tools"><div class="pills"><button v-for="[id,title] in categories" :class="{active:filter===id}" @click="filter=id">{{title}}</button></div><input class="search" v-model="search" placeholder="Найти вещь..." aria-label="Поиск вещей"></div>
    <div class="section-line"><h2>{{tab==='owner'?'Мой инвентарь':'Каталог вещей'}} <span>{{shown.length}}</span></h2><span class="muted">Вещь проверяется при получении</span></div>
    <div v-if="!shown.length" class="empty">Пока ничего не найдено. Попробуйте другую категорию или разместите вещь.</div>
    <div class="catalog-grid"><article v-for="i in shown" class="item-card" :key="i.id" @click="open(i)" tabindex="0" @keydown.enter="open(i)">
     <div class="item-picture" :class="i.category"><span class="status" :class="i.status">{{names[i.status]}}</span><PhotoView v-if="pic(i.id)" :id="pic(i.id).id"/><ItemArt v-else :category="i.category"/><span class="cell-label">Ячейка {{(s.state.cells.find((c:any)=>c.id===i.cell)?.number||'—').toString().padStart(2,'0')}}</span></div>
     <div class="item-copy"><small class="eyebrow">{{labels[i.category]||'Разное'}}</small><h3>{{i.name}}</h3><p>{{i.components.length}} предмета в комплекте <span>·</span> {{ratingText(i.owner_rating)}}</p><div class="card-bottom"><strong>{{money(i.daily_price)}} <small>/ сутки</small></strong><button class="round-arrow" aria-label="Посмотреть">↗</button></div></div>
    </article></div>
    <div class="how"><span>01<b>Выберите вещь</b></span><span>02<b>Проверьте за 5 минут</b></span><span>03<b>Верните в шкаф</b></span></div>
   </template>
   <template v-else-if="tab==='orders'">
    <span class="eyebrow">АРЕНДА ПОД КОНТРОЛЕМ</span><h1>Мои заказы</h1><p class="muted">Явка, осмотр и возврат сохраняются в истории заказа.</p>
    <div v-if="!rentals.length" class="empty">Заказов ещё нет. Выберите вещь в каталоге.</div>
    <div class="order-list"><article v-for="r in [...rentals].reverse()" class="order-row" @click="open(itemBy(r.item_id))"><div class="mini-art"><ItemArt :category="itemBy(r.item_id)?.category"/></div><div><small>ЗАКАЗ #{{r.id}} · {{r.renter__username}}</small><h3>{{itemBy(r.item_id)?.name}}</h3><p>{{names[r.state]}} · {{money(r.total)}}</p></div><span class="muted">{{r.due_at?'Вернуть до '+date(r.due_at):'Получить до '+date(r.reserved_until)}}</span><button class="round-arrow" aria-label="Открыть заказ">↗</button></article></div>
   </template>
   <template v-else-if="tab==='sim'">
    <div class="page-top"><div><span class="eyebrow">ЛАБОРАТОРИЯ</span><h1>Симулятор шкафа</h1><p class="muted">События меняют настоящие записи в локальной базе.</p></div><span class="time-badge">{{date(s.state.now)}}</span></div>
    <div class="panel"><h3>Часы прототипа</h3><p class="muted">Сдвиг действует для всех пользователей. Таймеры не сбрасываются при перезапуске.</p><div class="button-row"><Button v-for="[seconds,label] in [[299,'+ 299 секунд'],[300,'+ 5 минут'],[900,'+ 15 минут'],[1800,'+ 30 минут'],[86400,'+ 24 часа']]" :label="String(label)" severity="secondary" :disabled="s.busy" @click="s.act('advance',{seconds})"/></div></div>
    <div v-for="l in s.state.lockers" class="panel"><div class="section-line"><h2>{{l.name}}</h2><span :class="l.online?'good':'warning'">{{l.online?'● На связи':'● Без связи'}}</span></div><div class="locker-grid"><button v-for="c in s.state.cells.filter((c:any)=>c.locker_id===l.id)" class="cell" :class="{open:c.door_open,fault:c.fault,occupied:c.present}" @click="items.find((i:any)=>i.cell===c.id)&&open(items.find((i:any)=>i.cell===c.id))"><b>{{String(c.number).padStart(2,'0')}}</b><span>{{items.find((i:any)=>i.cell===c.id)?.name||'Свободна'}}</span><small>{{c.fault?'Ошибка замка':c.door_open?'Дверь открыта':c.present?'Вещь внутри':'Пусто'}}</small></button></div>
     <p class="muted">Пост {{l.post_rental_id?'занят заказом #'+l.post_rental_id:'свободен'}} · Питание {{l.power?'включено':'снято'}} · Кабель {{l.cable_connected?'подключён':l.cable_parked?'убран':'не убран'}}</p>
     <div class="button-row"><Button v-for="[mode,label] in [['offline','Нет связи'],['online','Восстановить связь'],['fault','Сбой поста'],['repair','Исправить пост'],['disconnect','Отсоединить кабель'],['retract','Собрать кабель']]" :label="label" severity="secondary" :disabled="s.busy" @click="s.act('locker',{locker:l.id,mode})"/></div>
    </div><div class="panel"><h3>Очередь</h3><p v-if="!s.state.tickets.length" class="muted">Сейчас никто не ждёт.</p><p v-for="(t,idx) in s.state.tickets">{{Number(idx)+1}}. Заказ #{{t.rental_id}} · {{t.operation==='issue'?'Получение':'Возврат'}} · {{date(t.joined_at)}}</p></div>
   </template>
   <template v-else-if="tab==='claims'">
    <span class="eyebrow">ОБРАТНАЯ СВЯЗЬ</span><h1>Обращения и разборы</h1><p class="muted">Жалоба блокирует выдачу вещи. Ответственность и сумму устанавливают отдельно.</p>
    <div v-if="!s.state.claims.length" class="empty">Открытых обращений нет.</div>
    <article v-for="c in [...s.state.claims].reverse()" class="panel"><div class="section-line"><h3>#{{c.id}} · {{itemBy(c.item_id)?.name}}</h3><span class="status">{{names[c.status]}}</span></div><p>{{c.description}}</p><p v-if="c.decision"><b>Решение</b> · {{c.decision}}</p><p v-if="Number(c.proposed_amount)">Предложено {{money(c.proposed_amount)}}</p><div class="button-row"><Button v-if="me.staff&&['open','appealed'].includes(c.status)" label="Рассмотреть" @click="scoreClaim(c)"/><Button v-if="c.status==='proposed'&&c.liable_user_id===me.id" label="Согласовать сумму" @click="s.act('claim_agree',{claim:c.id})"/><Button v-if="c.status==='agreed'&&c.liable_user_id===me.id" label="Оплатить · симуляция" @click="s.act('claim_pay',{claim:c.id})"/><Button v-if="['proposed','agreed','resolved'].includes(c.status)" label="Оспорить" severity="secondary" @click="scoreClaim(c)"/></div></article>
   </template>
   <template v-else-if="tab==='payments'">
    <span class="eyebrow">ФИНАНСЫ · СИМУЛЯЦИЯ</span><h1>Реестр операций</h1><p class="muted">Резерв, оплата, возврат денег и выплата владельцу — отдельные операции. Комиссия пилота — 20%.</p>
    <div class="panel"><h3>Возврат части или всей оплаты</h3><div class="form-grid"><label>Завершённый заказ<select v-model="refundRental"><option v-for="r in rentals.filter((r:any)=>r.state==='returned'&&r.started_at)" :value="r.id">#{{r.id}} · {{money(r.total)}}</option></select></label><label>Сумма возврата, ₽<input v-model.number="refundAmount" type="number" min="1"></label></div><Button label="Вернуть деньги · симуляция" :disabled="s.busy" @click="s.act('refund',{rental:refundRental,amount:refundAmount})"/></div><div class="panel table-wrap"><table><thead><tr><th>Заказ</th><th>Операция</th><th>Сумма</th><th>Статус</th><th>Дата</th></tr></thead><tbody><tr v-for="p in [...s.state.payments].reverse()"><td>#{{p.rental_id}}</td><td>{{names[p.kind]||p.kind}}</td><td>{{money(p.amount)}}</td><td>{{names[p.status]}}</td><td>{{date(p.created_at)}}</td></tr></tbody></table></div>
   </template>
   <template v-else-if="tab==='journal'">
    <span class="eyebrow">ИСТОРИЯ СОБЫТИЙ</span><h1>Журнал работы</h1><p class="muted">Последние 200 записей. Предыдущие события остаются в базе.</p>
    <div class="panel timeline"><div v-for="e in s.state.events" class="event"><span class="event-dot"></span><div><small>{{date(e.at)}} · {{e.actor}} <code>{{e.kind}}</code></small><p>{{e.description}}</p><small v-if="e.rental_id">Заказ #{{e.rental_id}}</small></div></div></div>
   </template>
   <template v-else-if="tab==='account'">
    <span class="eyebrow">ПРОФИЛЬ</span><h1>{{me.name}}</h1><div class="two-col"><div class="panel"><h3>Беру вещи</h3><strong class="big-number">{{ratingText(me.renter_rating)}}</strong><p class="muted">До 20 оценённых заказов за 12 месяцев.</p></div><div class="panel"><h3>Сдаю вещи</h3><strong class="big-number">{{ratingText(me.owner_rating)}}</strong><p class="muted">Считается отдельно от роли арендатора.</p></div></div>
    <div class="panel"><h3>История оценок</h3><p v-if="!s.state.ratings.length">Оценок пока нет.</p><div v-for="r in s.state.ratings" class="rating-row"><b>{{r.score}} / 5 · {{r.role==='renter'?'Арендатор':'Владелец'}} · #{{r.rental_id}}</b><p>{{r.reason}}</p><p v-if="r.disputed" class="warning">Оспорена. До пересмотра исключена из среднего.</p><template v-else-if="r.user_id===me.id"><input v-model="appealReason" placeholder="Основание возражения"><Button label="Оспорить" severity="secondary" @click="s.act('rating_appeal',{rating:r.id,reason:appealReason})"/></template><template v-if="me.staff&&r.disputed"><input v-model="scoreReason" placeholder="Основание пересмотра"><input v-model.number="score" type="number" min="1" max="5"><Button label="Пересмотреть" @click="s.act('rating_review',{rating:r.id,score,reason:scoreReason})"/></template></div></div>
    <div v-if="me.staff" class="panel"><h3>Подтвердить оценку после разбора</h3><p class="muted">Один балл за роль на заказ. Жалоба сама по себе не снижает рейтинг.</p><div class="form-grid"><label>Заказ<select v-model="rateRental"><option v-for="r in rentals.filter((r:any)=>['returned','closed','lost','cancelled'].includes(r.state))" :value="r.id">#{{r.id}} · {{itemBy(r.item_id)?.name}}</option></select></label><label>Роль<select v-model="scoreRole"><option value="renter">Арендатор</option><option value="owner">Владелец</option></select></label><label>Балл<input v-model.number="score" type="number" min="1" max="5"></label></div><label>Проверенное основание<textarea v-model="scoreReason"/></label><Button label="Подтвердить балл" @click="s.act('rate',{rental:rateRental,role:scoreRole,score,reason:scoreReason})"/></div>
   </template>
  </main>
  <footer><span>Полка · используйте, когда нужно</span><span>Локальный прототип / V1</span></footer>
 </div>
</div>

<Dialog v-model:visible="dialog" modal :header="freshItem?.name" class="detail-dialog" :style="{width:'920px',maxWidth:'96vw'}">
 <template v-if="freshItem">
 <div class="detail-grid"><section><div class="detail-art"><ItemArt :category="freshItem.category"/></div><p class="muted">{{freshItem.description}}</p><div class="facts"><span>Статус<b>{{names[freshItem.status]}}</b></span><span>Стоимость<b>{{money(freshItem.daily_price)}} / сутки</b></span><span>Владелец<b>{{freshItem.owner_name}}</b></span><span>Номер экземпляра<b>P-{{String(freshItem.id).padStart(4,'0')}}</b></span><span>Метка<b>{{freshItem.tag||'Ещё не привязана'}}</b></span><span v-if="freshItem.charge_required">Заряд<b>{{freshItem.charge_level}}%</b></span><span>Комплект<b>{{freshItem.components.join(', ')}}</b></span></div>
 <div v-if="myPhotoList.length" class="photo-grid"><a v-for="p in myPhotoList" :key="p.id" @click="selectedPhoto=p"><PhotoView :id="p.id"/><small>{{p.kind}} · {{p.width}}×{{p.height}}</small></a></div>
 <template v-if="isOwner||latestRental"><h3>Снимки экземпляра</h3><label>Этап<select v-model="photoKind"><option v-if="isOwner" value="catalog">Обложка</option><option v-if="isOwner&&['draft','ready'].includes(freshItem.status)" value="baseline">Первичный эталон</option><template v-if="latestRental"><option value="issue">Выдача</option><option value="return">Возврат</option><option value="damage">Повреждение</option></template></select></label><input type="file" accept="image/jpeg,image/png,image/webp" @change="uploadPhoto" :disabled="s.busy"><small class="muted">Оригинал сохраняется отдельно. JPEG / PNG / WebP, до 10 МБ.</small></template>
 </section><section class="detail-actions">
  <div v-if="freshItem.status==='available'&&freshItem.owner!==me.id&&!activeRentals.some((r:any)=>r.item_id===freshItem.id)" class="panel booking-form"><h3>Возьмите на своё время</h3><label>На сколько суток<input v-model.number="days" type="number" min="1" max="30"></label><div class="rules-box">Берите вещь, если умеете ей пользоваться. Осмотрите корпус, проверьте комплект и заряд. При странном звуке или повреждении остановитесь и сообщите нам. Верните весь комплект и закройте дверцу.</div><label class="checkbox"><input v-model="rules" type="checkbox">Я ознакомился с правилами и условиями ответственности</label><Button :label="'Забронировать · '+money(Number(freshItem.daily_price)*days)" :disabled="!rules||s.busy" @click="s.act('book',{item:freshItem.id,days,rules_accepted:rules})"/></div>
  <div v-if="isRenter&&latestRental" class="panel rental-panel"><span class="eyebrow">ЗАКАЗ #{{latestRental.id}}</span><h3>{{names[latestRental.state]}}</h3>
   <template v-if="['reserved','waiting'].includes(latestRental.state)"><p>Вы отвечаете за бережное обращение. Закройте дверцу даже при отказе. Пять минут начинаются после изъятия.</p><div class="button-stack"><Button v-if="latestRental.state==='reserved'" label="Я у шкафа · встать в очередь" :disabled="s.busy" @click="rentalAct('arrive')"/><Button v-if="latestRental.state==='waiting'&&!currentCell?.door_open" label="Моя очередь · открыть ячейку" :disabled="s.busy" @click="rentalAct('open')"/><Button v-if="latestRental.state==='waiting'&&currentCell?.door_open&&currentCell?.present" label="Взял вещь · подтвердить изъятие" :disabled="s.busy" @click="rentalAct('take')"/><Button label="Отменить бронь" severity="secondary" :disabled="s.busy" @click="rentalAct('cancel')"/></div><p v-if="ticket" class="muted">Вы в очереди. Ожидание не расходует время осмотра.</p></template>
   <Button v-if="currentCell?.door_open&&['waiting','checking'].includes(latestRental.state)" label="Закрыть дверцу" severity="secondary" :disabled="s.busy" @click="rentalAct('close_door')"/>
   <template v-if="latestRental.state==='checking'"><div class="countdown">{{timer}}</div><p class="muted">Проверьте предмет и комплект. При сомнении выберите возврат.</p><label v-if="freshItem.charge_required">Заряда достаточно?<select v-model="chargeAnswer"><option value="yes">Да</option><option value="no">Нет</option><option value="unknown">Не могу проверить</option></select></label><div class="button-stack"><Button label="Беру · начать аренду" :disabled="s.busy||currentCell?.door_open" @click="rentalAct('accept',{charge_answer:chargeAnswer})"/><Button label="Не беру · вернуть бесплатно" severity="secondary" :disabled="s.busy||currentCell?.door_open" @click="rentalAct('reject',{charge_answer:chargeAnswer})"/></div><div class="button-row"><Button label="Включить питание" severity="secondary" :disabled="s.busy" @click="rentalAct('power',{on:true})"/><Button label="Стоп" severity="secondary" :disabled="s.busy" @click="rentalAct('power',{on:false})"/></div></template>
   <template v-if="['active','return_due'].includes(latestRental.state)"><p>Вернуть до {{date(latestRental.due_at)}}</p><div class="button-stack"><Button v-if="!latestRental.return_requested_at" label="Я у шкафа · вернуть вещь" :disabled="s.busy" @click="rentalAct('arrive')"/><Button v-if="latestRental.return_requested_at&&!currentCell?.door_open" label="Моя очередь · открыть для возврата" :disabled="s.busy" @click="rentalAct('open')"/></div>
    <template v-if="currentCell?.door_open"><label>Считанная метка<input v-model="returnedTag"></label><label>Комплект · по одному в строке<textarea v-model="returnedParts"/></label><label v-if="freshItem.charge_required">Заряд при возврате, %<input type="number" min="0" max="100" v-model.number="chargeLevel"></label><label v-if="freshItem.charge_required" class="checkbox"><input type="checkbox" v-model="connected">Подключил к предусмотренной зарядке</label><label class="checkbox"><input type="checkbox" v-model="placed">Положил весь комплект</label><label class="checkbox"><input type="checkbox" v-model="closed">Закрыл дверцу</label><Button label="Подтвердить возврат" :disabled="s.busy||!placed||!closed" @click="rentalAct('return',{observed_tag:returnedTag,components:returnedParts.split('\n').map(x=>x.trim()).filter(Boolean),charge_level:chargeLevel,connected,placed,closed})"/></template>
   </template>
   <template v-if="['checking','active','return_due'].includes(latestRental.state)"><label>Есть проблема<textarea v-model="issue" placeholder="Например, странный гул двигателя"/></label><Button label="Сообщить и остановить выдачу" severity="danger" :disabled="s.busy||!issue.trim()" @click="rentalAct('report',{description:issue})"/></template>
   <p v-if="latestRental.returned_at" class="good">Квитанция R-{{latestRental.id}} · {{date(latestRental.returned_at)}}. Учёт времени остановлен.</p>
  </div>
  <div v-if="isOwner" class="panel"><h3>Паспорт и размещение</h3><Button v-if="freshItem.status==='withdrawn'" label="Разместить повторно" severity="secondary" @click="s.act('relist',{item:freshItem.id})"/>
   <template v-if="freshItem.status==='draft'"><p class="muted">Сначала загрузите снимок «Первичный эталон».</p><label>Нанесённая метка<input v-model="tag"></label><label>Повторно считанная метка<input v-model="observedTag"></label><label>Серийный номер<input v-model="serial"></label><label>Ячейка<select v-model="cell"><option v-for="c in s.state.cells.filter((c:any)=>!c.present&&!c.door_open&&!c.fault&&!items.some((i:any)=>i.cell===c.id))" :value="c.id">Ячейка {{c.number}}</option></select></label><Button label="Инициализировать экземпляр" :disabled="s.busy" @click="s.act('initialize',{item:freshItem.id,tag,observed_tag:observedTag,serial,cell})"/></template>
   <Button v-if="['ready','paused'].includes(freshItem.status)" label="Опубликовать" :disabled="s.busy" @click="s.act('publish',{item:freshItem.id})"/>
   <div v-if="freshItem.charge_required" class="rules-box">
    <b>Заряд {{freshItem.charge_level}}%</b>
    <p v-if="freshItem.charge_level>=80" class="good">Заряда достаточно для выдачи.</p>
    <p v-else-if="freshItem.charging_connected&&freshItem.charge_ready_at">Зарядка подключена. Готовность {{date(freshItem.charge_ready_at)}}.</p>
    <p v-else>Нужно подключить зарядку. Порог готовности — 80%.</p>
    <small class="muted">В этой версии зарядка моделируется. Для разряженной вещи ожидание — 30 минут. Оператор может ускорить время в разделе «Симулятор».</small>
   </div>
   <Button v-if="freshItem.charge_required&&!freshItem.charging_connected&&['charging','ready','available'].includes(freshItem.status)" label="Подключить к зарядке" severity="secondary" :disabled="s.busy" @click="s.act('charge',{item:freshItem.id})"/>
   <p v-if="freshItem.owner===me.id" class="muted">Это ваша вещь. После публикации пробную аренду можно оформить под другим аккаунтом, например renter.</p>
   <p v-if="freshItem.publish_after" class="muted">Повторная публикация после {{date(freshItem.publish_after)}}</p>
   <Button v-if="['available','ready','charging','paused','quarantine'].includes(freshItem.status)" label="Забрать свою вещь" severity="secondary" :disabled="s.busy" @click="s.act('withdraw',{item:freshItem.id})"/>
  </div>
  <div v-if="me.staff" class="panel"><h3>События и диагностика</h3><div class="button-row"><Button v-for="[mode,label] in [['open','Оставить дверь открытой'],['close','Закрыть'],['steal','Посторонний забрал'],['fault','Сбой замка'],['repair','Починить замок']]" :label="label" severity="secondary" :disabled="s.busy||!freshItem.cell" @click="s.act('cell',{item:freshItem.id,mode})"/></div><template v-if="freshItem.status==='quarantine'"><label>Результат диагностики<textarea v-model="diagnosis" placeholder="Что проверили и почему допустима повторная выдача"/></label><label class="checkbox"><input type="checkbox" v-model="independent">Независимая диагностика проведена</label><p v-if="freshItem.independent_check" class="warning">Повторный симптом. Независимая проверка обязательна.</p><Button label="Подтвердить исправность" :disabled="s.busy" @click="s.act('diagnose',{item:freshItem.id,note:diagnosis,independent})"/></template></div>
  <div v-if="s.error" class="error" role="alert">{{s.error}}</div><div v-if="s.notice" class="good">{{s.notice}}</div>
 </section></div>
 </template>
</Dialog>

<Dialog v-model:visible="newDialog" modal header="Разместить вещь" :style="{width:'580px',maxWidth:'95vw'}">
 <form @submit.prevent="createItem"><label>Название<input v-model="form.name" required maxlength="160"></label><label>Описание<textarea v-model="form.description" maxlength="4000"/></label><div class="form-grid"><label>Цена за сутки, ₽<input v-model.number="form.daily_price" type="number" min="1" max="100000" required></label><label>Категория<select v-model="form.category"><option v-for="[id,title] in categories.filter(x=>x[0]!=='all')" :value="id">{{title}}</option><option value="other">Разное</option></select></label></div><label>Комплект · по одному в строке<textarea v-model="form.components" required/></label><label class="checkbox"><input v-model="form.charge_required" type="checkbox">Нужна зарядка между арендами</label><p v-if="s.error" class="error">{{s.error}}</p><Button label="Создать заявку" type="submit" :disabled="s.busy"/></form>
</Dialog>
<Dialog :visible="!!selectedClaim" modal header="Разбор обращения" :style="{width:'580px',maxWidth:'95vw'}" @update:visible="selectedClaim=null">
 <template v-if="selectedClaim"><p>{{selectedClaim.description}}</p><template v-if="me.staff&&['open','appealed'].includes(selectedClaim.status)"><label>Основания решения<textarea v-model="claimNote"/></label><label>Ответственный<select v-model="liableRole"><option value="renter">Арендатор</option><option value="owner">Владелец</option></select></label><label>Подтверждённая сумма, ₽<input v-model.number="claimAmount" type="number" min="0"></label><div class="button-row"><Button label="Предложить решение" :disabled="s.busy" @click="s.act('claim_decide',{claim:selectedClaim.id,decision:claimNote,amount:claimAmount,liable_role:liableRole}).then(x=>{if(x)selectedClaim=null})"/><Button label="Снять претензию" severity="secondary" :disabled="s.busy" @click="s.act('claim_decide',{claim:selectedClaim.id,decision:claimNote,dismiss:true}).then(x=>{if(x)selectedClaim=null})"/></div></template><template v-else><label>Основания возражения<textarea v-model="appealReason"/></label><Button label="Передать на пересмотр" :disabled="s.busy" @click="s.act('claim_appeal',{claim:selectedClaim.id,reason:appealReason}).then(x=>{if(x)selectedClaim=null})"/></template><p class="error" v-if="s.error">{{s.error}}</p></template>
</Dialog>

<Dialog :visible="!!selectedPhoto" modal header="Снимок экземпляра" :style="{width:'900px',maxWidth:'96vw'}" @update:visible="selectedPhoto=null">
 <div v-if="selectedPhoto" class="photo-preview"><PhotoView :id="selectedPhoto.id" large/><p>{{selectedPhoto.kind}} · {{date(selectedPhoto.created_at)}} · {{selectedPhoto.width}} × {{selectedPhoto.height}}</p><p class="muted hash">SHA-256 {{selectedPhoto.digest}}</p><Button label="Скачать неизменённый оригинал" :disabled="s.busy" @click="downloadOriginal(selectedPhoto)"/></div>
</Dialog>
</template>
