import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'cn.zhiyue.qisi',
  appName: '知阅启思',
  webDir: 'dist',
  server: {
    androidScheme: 'https'
  },
  android: {
    backgroundColor: '#121d2b',
    allowMixedContent: false
  },
  plugins: {
    StatusBar: {
      style: 'DARK',
      backgroundColor: '#141E2B',
      overlaysWebView: false
    }
  }
}

export default config
