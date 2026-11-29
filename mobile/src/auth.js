import * as SecureStore from 'expo-secure-store';
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { Api, setToken, setUnauthorizedHandler } from './api';
import { registerForPush } from './push';

const TOKEN_KEY = 'lastbite_token';
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  const signOut = useCallback(async () => {
    setToken(null);
    setUser(null);
    try {
      await SecureStore.deleteItemAsync(TOKEN_KEY);
    } catch (e) {}
  }, []);

  const start = useCallback(async (token, u) => {
    setToken(token);
    await SecureStore.setItemAsync(TOKEN_KEY, token);
    setUser(u);
    registerForPush();
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => signOut());
    (async () => {
      try {
        const token = await SecureStore.getItemAsync(TOKEN_KEY);
        if (token) {
          setToken(token);
          const me = await Api.me();
          setUser(me);
          registerForPush();
        }
      } catch (e) {
        // нет сети или токен устарел — покажем экран входа
        if (e.status === 401) await signOut();
      } finally {
        setReady(true);
      }
    })();
  }, [signOut]);

  const value = useMemo(
    () => ({
      user,
      ready,
      async signIn(email, password) {
        const { token, user: u } = await Api.login(email, password);
        await start(token, u);
      },
      async signUp(data) {
        const { token, user: u } = await Api.register(data);
        await start(token, u);
      },
      signOut,
      async deleteAccount() {
        await Api.deleteMe();
        await signOut();
      },
    }),
    [user, ready, start, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
