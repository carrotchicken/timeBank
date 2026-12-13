/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 天地图浏览器端密钥（.env.local） */
  readonly VITE_TIANDITU_KEY: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
