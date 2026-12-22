/** 0 a 1 vira por cento inteiro. Nunca diz o número cheio: só está pronto quando o app avisa. */
export const porcento = (f?: number | null) => Math.min(100 - 1, Math.floor((f ?? 0) * 100))
