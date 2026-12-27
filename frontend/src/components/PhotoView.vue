<script setup lang="ts">
import {onBeforeUnmount,ref,watch} from 'vue'
import {usePolka} from '../store'
const props=defineProps<{id:number,large?:boolean}>()
const store=usePolka(),url=ref(''),failed=ref(false)
let controller:AbortController|undefined
function clear(){controller?.abort();if(url.value)URL.revokeObjectURL(url.value);url.value=''}
watch(()=>[props.id,props.large],async()=>{
 clear();failed.value=false;controller=new AbortController()
 try{
  const r=await fetch('/api/photos/'+props.id+'/'+(props.large?'preview':'thumbnail')+'/',{headers:{Authorization:'Token '+store.token},signal:controller.signal})
  if(!r.ok)throw Error()
  url.value=URL.createObjectURL(await r.blob())
 }catch(e){if(!(e instanceof DOMException && e.name==='AbortError'))failed.value=true}
},{immediate:true})
onBeforeUnmount(clear)
</script>
<template><img v-if="url" :src="url" loading="lazy" alt="Снимок экземпляра"><span v-else class="muted">{{failed?'Снимок недоступен':'Загрузка…'}}</span></template>
