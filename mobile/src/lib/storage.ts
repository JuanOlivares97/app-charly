import * as SecureStore from 'expo-secure-store';

// Tokens de sesión en el llavero del teléfono (Keychain / Keystore).
export const storage = {
  get: (key: string) => SecureStore.getItemAsync(key),
  set: (key: string, value: string) => SecureStore.setItemAsync(key, value),
  remove: (key: string) => SecureStore.deleteItemAsync(key),
};
