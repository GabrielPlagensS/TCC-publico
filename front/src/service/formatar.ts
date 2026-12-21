const numero = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });

/** 72.456 -> "72,5%" */
export const porcento = (valor: number): string => `${numero.format(valor)}%`;
