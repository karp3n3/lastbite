import React, { useState } from 'react';
import { Text } from 'react-native';

import { useAuth } from '../../auth';
import { space } from '../../theme';
import { Button, Chips, ErrorBox, Form, Input, styles } from '../../ui';

export default function RegisterScreen() {
  const { signUp } = useAuth();
  const [role, setRole] = useState('customer');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!name.trim()) return setError(role === 'partner' ? 'Укажите ваше имя или название компании' : 'Укажите имя');
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) return setError('Проверьте email');
    if (password.length < 8) return setError('Пароль — минимум 8 символов');
    setBusy(true);
    setError(null);
    try {
      await signUp({ name: name.trim(), email: email.trim(), password, role });
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Form>
      <Text style={styles.section}>Кто вы</Text>
      <Chips
        value={role}
        onChange={setRole}
        options={[
          { value: 'customer', label: 'Хочу покупать' },
          { value: 'partner', label: 'Я заведение' },
        ]}
      />
      <Text style={[styles.muted, { marginBottom: space(5) }]}>
        {role === 'partner'
          ? 'Вы сможете выкладывать боксы с излишками и выдавать заказы по коду.'
          : 'Бронируйте боксы рядом и забирайте их по коду в указанное время.'}
      </Text>
      <ErrorBox message={error} />
      <Input label={role === 'partner' ? 'Контактное лицо' : 'Имя'} value={name} onChangeText={setName} autoComplete="name" />
      <Input label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" />
      <Input label="Пароль" value={password} onChangeText={setPassword} secureTextEntry hint="Минимум 8 символов" autoComplete="new-password" textContentType="newPassword" />
      <Button title="Зарегистрироваться" onPress={submit} loading={busy} />
    </Form>
  );
}
