import type {CapacitorConfig} from '@capacitor/cli'
const url=process.env.POLKA_MOBILE_URL
const config:CapacitorConfig={
  appId:'dev.polka.renting',appName:'Полка',webDir:'dist',
  ...(url?{server:{url,cleartext:url.startsWith('http://')}}:{})
}
export default config
