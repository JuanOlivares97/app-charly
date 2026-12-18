import { useQuery } from '@tanstack/react-query';
import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';
import { Platform } from 'react-native';

import { apiBytes } from './api';

/**
 * Boleta de una compra. El backend entrega el PDF que arma Odoo con el formato del SII
 * (el mismo de la oficina y de la consulta pública) y una imagen PNG de ese mismo PDF
 * para verla dentro de la app sin visor de PDF.
 */

function toBase64(bytes: Uint8Array): string {
  let binary = '';
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk) as unknown as number[]);
  }
  return btoa(binary);
}

/** Ancho/alto que viene en la cabecera IHDR del PNG. */
function pngRatio(bytes: Uint8Array): number {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const w = view.getUint32(16);
  const h = view.getUint32(20);
  return w && h ? w / h : 0.35;
}

export type BoletaImage = { uri: string; ratio: number };

/** Imagen de la boleta. Una boleta emitida no cambia: queda en caché mientras la app esté abierta. */
export function useBoletaImage(orderId: number, enabled: boolean) {
  return useQuery({
    queryKey: ['boleta-png', orderId],
    queryFn: async (): Promise<BoletaImage> => {
      const bytes = new Uint8Array(await apiBytes(`/purchases/${orderId}/boleta.png`));
      return { uri: `data:image/png;base64,${toBase64(bytes)}`, ratio: pngRatio(bytes) };
    },
    enabled,
    staleTime: Infinity,
    gcTime: 15 * 60_000,
    retry: 1,
  });
}

/** Descarga el PDF y abre el menú de compartir (guardar en Archivos, WhatsApp, correo, abrir con un lector…). */
export async function shareBoletaPdf(orderId: number, filename: string) {
  const bytes = await apiBytes(`/purchases/${orderId}/boleta.pdf?download=1`);
  if (Platform.OS === 'web') {
    const url = URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    return;
  }
  const file = new File(Paths.cache, filename.replace(/[\\/:*?"<>|]+/g, '_'));
  if (file.exists) file.delete();
  file.create();
  await file.write(new Uint8Array(bytes));
  await Sharing.shareAsync(file.uri, { mimeType: 'application/pdf', UTI: 'com.adobe.pdf', dialogTitle: filename });
}
