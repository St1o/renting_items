<script setup lang="ts">defineProps<{category:string}>()</script>
<template>
<svg viewBox="0 0 320 208" aria-hidden="true" class="item-art">
<ellipse cx="161" cy="179" rx="97" ry="10" fill="currentColor" opacity=".08"/>
<g v-if="category==='camera'">
 <rect x="76" y="53" width="164" height="109" rx="19" fill="#283d3a"/><rect x="85" y="63" width="146" height="87" rx="13" fill="#40534e"/>
 <rect x="98" y="77" width="59" height="44" rx="5" fill="#b6ccad"/><circle cx="195" cy="99" r="29" fill="#182a28"/><circle cx="195" cy="99" r="18" fill="#53776c"/><circle cx="195" cy="99" r="10" fill="#c3d1bd"/>
 <rect x="96" y="139" width="49" height="5" rx="2" fill="#a7bfa3"/><rect x="134" y="163" width="50" height="12" rx="5" fill="#344c43"/>
</g>
<g v-else-if="category==='drill'">
 <path d="M75 64h126l19 12v55H103L75 116z" fill="#297b77"/><path d="M124 116h52l-13 51h-41z" fill="#263e3c"/><rect x="111" y="160" width="70" height="18" rx="5" fill="#b64a36"/>
 <path d="M221 83h34v29h-34z" fill="#354a46"/><path d="M253 95h34v7h-34" fill="#778a81"/><path d="M87 82h75v15H87z" fill="#193f3b"/><circle cx="186" cy="92" r="12" fill="#c2d8c0"/>
</g>
<g v-else-if="category==='projector'">
 <path d="M67 83l19-30h158l17 30v66H67z" fill="#e2dfcd" stroke="#899884" stroke-width="2"/><rect x="79" y="86" width="170" height="53" rx="10" fill="#c6cdb9"/>
 <circle cx="203" cy="111" r="24" fill="#354d45"/><circle cx="203" cy="111" r="14" fill="#8dab95"/><path d="M91 100h58m-58 11h58m-58 11h58" stroke="#8c9b84" stroke-width="4"/><rect x="140" y="64" width="30" height="7" rx="3" fill="#83957c"/>
</g>
<g v-else>
 <rect x="108" y="71" width="100" height="93" rx="25" fill="#e6b84d"/><rect x="119" y="57" width="79" height="24" rx="10" fill="#31453c"/><path d="M206 102c60-13 41 38 67 40" fill="none" stroke="#42554a" stroke-width="15"/><path d="M130 58V45h51v13" fill="none" stroke="#42554a" stroke-width="8"/>
 <circle cx="126" cy="163" r="14" fill="#263e36"/><circle cx="192" cy="163" r="14" fill="#263e36"/><path d="M272 142v25m-18 4h41" stroke="#42554a" stroke-width="10" stroke-linecap="round"/>
</g>
</svg>
</template>
