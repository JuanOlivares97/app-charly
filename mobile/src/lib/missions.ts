import { useApi } from './use-api';

/** Contrato en docs/api-misiones.md. Los textos llegan armados desde el backend. */
export type MissionPrize = { target: number; points: number; reached: boolean; given: number | null };
export type Mission = {
  id: number;
  title: string;
  color: string;
  goal: 'orders' | 'amount' | 'product_qty' | 'product_amount';
  value: number;
  target: number;
  prizes: MissionPrize[];
  /** Puntos del próximo premio, o lo que ya ganó si está completada. */
  points: number;
  completed: boolean;
  /** "Te faltan 2 compras" */
  hint: string;
  /** "12 días", "Escalón 2 de 3" */
  note: string | null;
  progress_label: string;
  days_left: number | null;
};
export type MissionEntry = { date: string; store: string; total: number; value: number };
export type MissionDetail = Mission & {
  description: string | null;
  image_url: string | null;
  rules: string[];
  dates: string;
  stores: string[];
  products: string[];
  entries: MissionEntry[];
};

export const useMissions = () => useApi<Mission[]>('/missions');
export const useMission = (id: string) => useApi<MissionDetail>(`/missions/${id}`);

/** 1000 -> "1.000" */
export function thousands(n: number): string {
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}
