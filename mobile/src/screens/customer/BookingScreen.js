import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Alert, Linking, ScrollView, Text, View } from 'react-native';

import { Api } from '../../api';
import { money, pickupWindow, STATUS } from '../../format';
import { colors, space } from '../../theme';
import { Badge, Button, Card, styles } from '../../ui';

export default function BookingScreen({ route, navigation }) {
  const [booking, setBooking] = useState(route.params.booking);
  const [busy, setBusy] = useState(false);
  const st = STATUS[booking.status] || STATUS.active;
  const active = booking.status === 'active';

  function cancel() {
    Alert.alert('Отменить бронь?', 'Бокс снова станет доступен другим покупателям.', [
      { text: 'Нет', style: 'cancel' },
      {
        text: 'Отменить бронь',
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          try {
            setBooking(await Api.cancelBooking(booking.id));
          } catch (e) {
            Alert.alert('Не получилось', e.message);
          } finally {
            setBusy(false);
          }
        },
      },
    ]);
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.formContent}>
      <Card style={{ alignItems: 'center', paddingVertical: space(8), borderColor: active ? colors.primary : colors.border, borderWidth: active ? 2 : 1 }}>
        <Badge label={st.label} tone={st.tone} />
        <Text style={[styles.muted, { marginTop: space(4) }]}>{active ? 'Покажите код на кассе' : 'Код заказа'}</Text>
        <Text
          selectable
          style={{ fontSize: 44, fontWeight: '900', letterSpacing: 8, color: active ? colors.primary : colors.muted, marginTop: space(2) }}
        >
          {booking.code}
        </Text>
      </Card>

      <Card>
        <Text style={styles.h2}>{booking.listing.title}</Text>
        <Text style={[styles.body, { marginTop: space(1) }]}>
          {booking.quantity} шт. · {money(booking.total_price)} · оплата при получении
        </Text>
        <View style={[styles.row, { marginTop: space(4) }]}>
          <Ionicons name="time-outline" size={20} color={colors.primary} />
          <Text style={[styles.body, { marginLeft: space(2), fontWeight: '600' }]}>
            {pickupWindow(booking.listing.pickup_start, booking.listing.pickup_end)}
          </Text>
        </View>
        <View style={[styles.row, { marginTop: space(3), alignItems: 'flex-start' }]}>
          <Ionicons name="storefront-outline" size={20} color={colors.primary} />
          <Text style={[styles.body, { marginLeft: space(2), flex: 1 }]}>
            {booking.venue.name}
            {'\n'}
            <Text style={{ color: colors.muted }}>{booking.venue.address}</Text>
          </Text>
        </View>
      </Card>

      {booking.venue.phone ? (
        <Button title={`Позвонить: ${booking.venue.phone}`} variant="secondary" onPress={() => Linking.openURL(`tel:${booking.venue.phone.replace(/[^\d+]/g, '')}`)} style={{ marginBottom: space(3) }} />
      ) : null}
      {active ? <Button title="Отменить бронь" variant="danger" onPress={cancel} loading={busy} /> : null}
      <Button title="Все брони" variant="secondary" onPress={() => navigation.navigate('Tabs', { screen: 'Bookings' })} style={{ marginTop: space(3) }} />
    </ScrollView>
  );
}
