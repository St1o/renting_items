import {defineStore} from 'pinia'
import {ref} from 'vue'
export const usePolka=defineStore('polka',()=>{
  const token=ref(sessionStorage.getItem('polka-token')||'')
  const state=ref<any>(null)
  const error=ref('')
  const notice=ref('')
  const busy=ref(false)
  async function api(path:string,options:RequestInit={}){
    const headers=new Headers(options.headers)
    if(token.value)headers.set('Authorization','Token '+token.value)
    if(options.body && !(options.body instanceof FormData))headers.set('Content-Type','application/json')
    const response=await fetch('/api/'+path,{...options,headers})
    if(!response.ok){
      if(response.status===401){token.value='';sessionStorage.removeItem('polka-token');state.value=null}
      const msg=await response.json().catch(()=>({detail:'Сервер не ответил. Проверьте backend.'}))
      const flat=(x:any):string=>typeof x==='string'?x:Array.isArray(x)?x.map(flat).join(' '):Object.values(x).map(flat).join(' ')
      throw new Error(flat(msg))
    }
    return response.json()
  }
  async function refresh(){if(token.value)state.value=await api('state/')}
  async function run(fn:()=>Promise<any>){
    if(busy.value)return
    busy.value=true;error.value='';notice.value=''
    try{await fn()}catch(e){error.value=e instanceof Error?e.message:'Не удалось выполнить действие.'}
    finally{busy.value=false}
  }
  async function login(username:string,password:string,register=false,name=''){
    await run(async()=>{
      const r=await api(register?'register/':'login/',{method:'POST',body:JSON.stringify({username,password,name})})
      token.value=r.token;sessionStorage.setItem('polka-token',r.token);await refresh()
    })
  }
  async function logout(){
    await run(async()=>{await api('logout/',{method:'POST'});token.value='';state.value=null;sessionStorage.removeItem('polka-token')})
  }
  async function act(kind:string,data:Record<string,any>={}){
    let result:any
    await run(async()=>{
      result=await api('action/',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({kind,data})})
      notice.value=result.message;await refresh()
    })
    return result
  }
  async function upload(item:number,kind:string,file:File,rental?:number){
    await run(async()=>{
      const form=new FormData();form.set('item',String(item));form.set('kind',kind);form.set('file',file)
      if(rental)form.set('rental',String(rental))
      await api('photos/',{method:'POST',body:form});notice.value='Снимок и миниатюры сохранены.';await refresh()
    })
  }
  return {token,state,error,notice,busy,api,run,login,logout,refresh,act,upload}
})
export const names:Record<string,string>={
 draft:'Нужна инициализация',ready:'Готова к публикации',available:'Можно взять',reserved:'Забронировано',
 waiting:'В очереди',checking:'Осмотр 5 минут',rented:'В аренде',active:'В аренде',return_due:'Нужно вернуть',
 returned:'Возврат принят',closed:'Завершено',cancelled:'Отменено',quarantine:'Нужна проверка',
 charging:'Заряжается',paused:'Пауза публикации',withdrawn:'У владельца',lost:'Розыск',
 open:'На рассмотрении',proposed:'Предложено возмещение',agreed:'Сумма согласована',resolved:'Урегулировано',
 dismissed:'Претензия снята',appealed:'Повторный разбор',
 hold:'Резерв суммы',capture:'Оплата аренды',release:'Снятие резерва',refund:'Возврат денег',
 commission:'Комиссия сервиса',owner_payout:'Выплата владельцу',commission_adjustment:'Пересчёт комиссии',
 owner_adjustment:'Пересчёт выплаты',confirmed:'Подтверждено',unknown:'На сверке',
}
export const money=(v:any)=>new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB',maximumFractionDigits:2}).format(Number(v||0))
export const date=(v:any)=>v?new Date(v).toLocaleString('ru-RU'):'—'
