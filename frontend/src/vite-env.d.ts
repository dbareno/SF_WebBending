/// <reference types="vite/client" />

interface ImportMetaEnv {
    readonly VITE_PORT: string
    readonly VITE_API_BASE_URL: string
    readonly VITE_WS_URL: string
}

interface ImportMeta {
    readonly env: ImportMetaEnv
}

declare module '*.svg' {
    const content: string
    export default content
}

declare module '*.png' {
    const content: string
    export default content
}

declare module '*.jpg' {
    const content: string
    export default content
}
