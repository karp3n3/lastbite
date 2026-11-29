import React, { useState } from 'react';
import { Alert, FlatList, RefreshControl, Text, TextInput, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow } from '../../format';
import { colors, space } from '../../theme';
import { Button, Card, Empty, ErrorBox, Loading, styles, useLoader } from '../../ui';

export default function RedeemScreen() {
  const list = useLoader(() => Api.partnerBookings('active'));
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function redeem(value) {
    const c = (value || code).trim().toUpperCase();
    if (c.length < 4) return setError('Введите код покупателя');
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const b = await Api.redeem(c);
      setResult(b);
      setCode('');
      list.setData((list.data || []).filter((x) => x.id !== b.id));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function confirmRedeem(b) {
    Alert.alert('Выдать заказ?', `${b.customer_name} · ${b.listing.title} × ${b.quantity}\nКод ${b.code}`, [
      { text: 'Отмена', style: 'cancel' },
      { text: 'Выдать', onPress: () => redeem(b.code) },
    ]);
  }

  if (list.loading) return <Loading />;

  return (
    <FlatList
      style={styles.screen}
      contentContainerStyle={styles.listContent}
      keyboardShouldPersistTaps="handled"
      data={list.data || []}
      keyExtractor={(i) => String(i.id)}
      refreshControl={<RefreshControl refreshing={list.refreshing} onRefresh={list.refresh} tintColor={colors.primary} />}
      ListHeaderComponent={
        <View>
          <Card>
            <Text style={styles.h2}>Код покупателя</Text>
            <TextInput
              value={code}
              onChangeText={(t) => setCode(t.toUpperCase())}
              autoCapitalize="characters"
              autoCorrect={false}
              maxLength={8}
              placeholder="A7K3QX"
              placeholderTextColor="#C2BDB4"
              onSubmitEditing={() => redeem()}
              style={{
                fontSize: 32,
                fontWeight: '800',
                letterSpacing: 6,
                textAlign: 'center',
                paddingVertical: space(3),
                marginVertical: space(3),
                borderWidth: 1,
                borderColor: colors.border,
                borderRadius: 12,
                color: colors.text,
              }}
            />
            <Button title="Выдать заказ" onPress={() => redeem()} loading={busy} />
          </Card>
          <ErrorBox message={error} />
          {result ? (
            <Card style={{ backgroundColor: colors.primarySoft, borderColor: colors.primary }}>
              <Text style={[styles.h2, { color: colors.primary }]}>✓ Выдано</Text>
              <Text style={[styles.body, { marginTop: space(1) }]}>
                {result.customer_name} · {result.listing.title} × {result.quantity}
              </Text>
              <Text style={[styles.body, { fontWeight: '700', marginTop: space(1) }]}>К оплате: {money(result.total_price)}</Text>
            </Card>
          ) : null}
          <ErrorBox message={list.error} onRetry={list.reload} />
          <Text style={[styles.section, { marginTop: space(3) }]}>Ожидают выдачи</Text>
        </View>
      }
      ListEmptyComponent={list.data ? <Empty title="Активных броней нет" text="Когда покупатель забронирует бокс, он появится здесь." /> : null}
      renderItem={({ item }) => (
        <Card>
          <View style={styles.between}>
            <Text style={[styles.h2, { flex: 1 }]}>{item.customer_name}</Text>
            <Text style={{ fontSize: 18, fontWeight: '800', letterSpacing: 2, color: colors.primary }}>{item.code}</Text>
          </View>
          <Text style={[styles.muted, { marginTop: space(1) }]}>
            {item.listing.title} × {item.quantity} · {money(item.total_price)}
          </Text>
          <View style={[styles.between, { marginTop: space(3) }]}>
            <Text style={styles.muted}>{pickupWindow(item.listing.pickup_start, item.listing.pickup_end)}</Text>
            <Button title="Выдать" small onPress={() => confirmRedeem(item)} />
          </View>
        </Card>
      )}
    />
  );
}
