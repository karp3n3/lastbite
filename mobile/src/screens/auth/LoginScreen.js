import React, { useState } from 'react';
import { Text, View } from 'react-native';

import { useAuth } from '../../auth';
import { colors, space } from '../../theme';
import { Button, ErrorBox, Form, Input, styles } from '../../ui';

export default function LoginScreen({ navigation }) {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!email.trim() || !password) {
      setError('Введите email и пароль');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await signIn(email.trim(), password);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Form>
      <View style={{ marginTop: space(10), marginBottom: space(8) }}>
        <Text style={{ fontSize: 40, fontWeight: '900', color: colors.primary, letterSpacing: -1 }}>LastBite</Text>
        <Text style={[styles.body, { color: colors.muted, marginTop: space(2), fontSize: 17 }]}>
          Вкусная еда из кафе и магазинов со скидкой — вместо того чтобы её выбросили.
        </Text>
      </View>
      <ErrorBox message={error} />
      <Input label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" textContentType="emailAddress" />
      <Input label="Пароль" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" textContentType="password" onSubmitEditing={submit} />
      <Button title="Войти" onPress={submit} loading={busy} />
      <Button title="Создать аккаунт" variant="secondary" onPress={() => navigation.navigate('Register')} style={{ marginTop: space(3) }} />
    </Form>
  );
}
