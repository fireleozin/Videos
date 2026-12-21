// Módulo vazio no lugar de dois pacotes que o jassub traz e o app não pode ou não precisa levar (ver resolve.alias no
// vite.config.ts): rvfc-polyfill (licença GPL-3.0) e lfa-ponyfill (procura fontes no Google; aqui tudo é local).
export const queryRemoteFonts = async (): Promise<never[]> => []
export default undefined
