export const formatNumber = (value: number) => value.toLocaleString('pt-BR');
export const silver = (value: number) => `${formatNumber(value)} pratas`;
export const formatDate = (iso: string) =>
  new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
/** Só o dia, sem passar por fuso horário. */
export const formatDay = (day: string) => day.split('-').reverse().join('/');
