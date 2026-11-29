import React, { useState } from 'react';
import { Alert, Linking, ScrollView, Text } from 'react-native';

import { useAuth } from '../auth';
import { space } from '../theme';
import { Button, Card, styles } from '../ui';

export default function ProfileScreen({ navigation }) {
  const { user, signOut, deleteAccount } = useAuth();
  const [busy, setBusy] = useState(false);

  function confirmDelete() {
    Alert.alert(
      'Удалить аккаунт?',
      'Активные брони будут отменены, данные профиля удалены. Это действие нельзя отменить.',
      [
        { text: 'Отмена', style: 'cancel' },
        {
          text: 'Удалить',
          style: 'destructive',
          onPress: async () => {
            setBusy(true);
            try {
              await deleteAccount();
            } catch (e) {
              setBusy(false);
              Alert.alert('Не получилось', e.message);
            }
          },
        },
      ],
    );
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.formContent}>
      <Card>
        <Text style={styles.h2}>{user.name}</Text>
        <Text style={[styles.muted, { marginTop: space(1) }]}>{user.email}</Text>
        <Text style={[styles.muted, { marginTop: space(1) }]}>{user.role === 'partner' ? 'Аккаунт заведения' : 'Покупатель'}</Text>
      </Card>

      {user.is_admin ? (
        <Button title="Модерация заведений" variant="secondary" onPress={() => navigation.navigate('Admin')} style={{ marginBottom: space(3) }} />
      ) : null}

      <Button
        title="Написать в поддержку"
        variant="secondary"
        onPress={() => Linking.openURL('mailto:support@lastbite.kz?subject=LastBite')}
        style={{ marginBottom: space(3) }}
      />
      <Button title="Выйти" variant="secondary" onPress={signOut} style={{ marginBottom: space(8) }} />
      <Button title="Удалить аккаунт" variant="danger" onPress={confirmDelete} loading={busy} />
    </ScrollView>
  );
}
